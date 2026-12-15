"""Read-only by default; one explicitly operator-pinned scaffold creation path."""

import json
import logging
import sys

# Must precede SDK/parser imports; dependencies never belong inside inspected roots.
sys.dont_write_bytecode = True

from . import __version__
from .access import AccessError, load_root, read_control_plane, read_operation_metadata
from .launch import LaunchBinding, load_launch
from . import preparation
from .scaffold import parameter_schema
from .framework_resources import FRAMEWORK_VERSION
from .shared_tools import SharedTools, verified_reader

MAX_PAYLOAD = 64 * 1024
MAX_PUBLIC_ERROR = 1024
MAX_DIAGNOSTIC = 4096


def parser_module():
    return verified_reader(FRAMEWORK_VERSION)


def payload_bytes(state):
    """Wire contract: compact UTF-8 JSON of the inner 21-field controlPlane object."""
    return json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def get_state(root, *, framework_version=FRAMEWORK_VERSION, framework_binding=None):
    try:
        provider = SharedTools(framework_version, root, framework_binding)
        reader = provider.reader
        metadata_reader = lambda reference: read_operation_metadata(root, reference)
        token = reader.operation_guard.check(root.path, metadata_reader)
        document = read_control_plane(root).decode("utf-8-sig", errors="strict")
        state = reader.parse_state(document)
        if len(payload_bytes(state)) > MAX_PAYLOAD:
            raise AccessError("Control Plane exceeds output limit")
        reader.operation_guard.ensure_unchanged(root.path, token, metadata_reader)
        provider.validate()
        return {"controlPlane": state}
    except (AccessError, OSError, UnicodeError, ValueError):
        # Parser exceptions may contain document fields: never forward them.
        raise AccessError("Control Plane is unavailable, invalid, changed, or exceeds limits") from None


def diagnostic(message):
    # Callers supply static strings only. Oversize diagnostics are rejected, not truncated.
    if len((message + "\n").encode("utf-8")) > MAX_DIAGNOSTIC:
        message = "adapt-mcp: diagnostic exceeds limit"
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


class SafeWriter:
    """Sanitize SDK-level errors before the official STDIO serializer sees them."""

    def __init__(self, stream):
        self.stream = stream

    async def send(self, item):
        import mcp_types as types
        from dataclasses import replace
        if isinstance(item.message, types.JSONRPCError):
            from .framework_binding import public_error
            safe = types.JSONRPCError(jsonrpc="2.0", id=item.message.id,
                                      error=types.ErrorData(code=item.message.error.code,
                                                            message=public_error(item.message.error.message)))
            item = replace(item, message=safe)
        if len(item.message.model_dump_json(by_alias=True, exclude_unset=True).encode('utf-8')) > preparation.MAX_WIRE_OUTPUT_BYTES:
            raise AccessError('MCP response frame exceeds limit')
        await self.stream.send(item)

    async def aclose(self):
        await self.stream.aclose()

    async def __aenter__(self):
        await self.stream.__aenter__()
        return self

    async def __aexit__(self, *args):
        return await self.stream.__aexit__(*args)


class BoundedInput:
    """Bound UTF-8 frame allocation before the SDK parses requests."""
    def __init__(self, stream):
        self.stream = stream

    def readline(self):
        line = self.stream.readline(preparation.MAX_WIRE_BYTES + 1)
        if len(line) > preparation.MAX_WIRE_BYTES:
            raise AccessError('MCP request frame exceeds limit')
        return line.decode('utf-8')


def tool_definitions(fields, creation_enabled=False):
    state_output = {"type": "object", "required": ["controlPlane"], "additionalProperties": False,
                    "properties": {"controlPlane": {"type": "object", "required": list(fields),
                                    "additionalProperties": False,
                                    "properties": {f: {"type": "string"} for f in fields}}}}
    sha_schema = {'type': 'string', 'pattern': '^[a-f0-9]{64}$'}
    plan_properties = {
        'parameters': parameter_schema(), 'frameworkVersion': {'type': 'string'}, 'templateIdentity': sha_schema,
        'workspaceIdentity': {'type': 'object', 'required': ['path', 'device', 'inode'], 'additionalProperties': False,
                              'properties': {'path': {'type': 'string', 'maxLength': 1024},
                                             'device': {'type': 'integer'}, 'inode': {'type': 'integer'}}},
        'fileInventory': {'type': 'object', 'maxProperties': preparation.MAX_PLAN_FILES, 'additionalProperties': sha_schema},
        'directories': {'type': 'array', 'maxItems': preparation.MAX_PLAN_FILES, 'items': {'type': 'string', 'maxLength': 1024}},
        'conflicts': {'type': 'array', 'maxItems': preparation.scaffold.MAX_ENTRIES, 'items': {'type': 'string', 'maxLength': 1024}},
        'pendingResponsibilities': {'type': 'array', 'maxItems': 8, 'items': {'type': 'string', 'maxLength': 1024}},
        'previewIdentity': sha_schema, 'canProceed': {'type': 'boolean'},
        'semanticInitialization': {'type': 'string', 'const': 'PENDING_HUMAN_OR_AI_REVIEW'},
        'mcpScaffoldMutationSupported': {'type': 'boolean', 'const': creation_enabled}}
    plan_output = {'type': 'object', 'additionalProperties': False, 'required': list(plan_properties), 'properties': plan_properties}
    cap_properties = {key: {'type': kind} for key, kind in {
        'runtimeVersion': 'string', 'frameworkVersion': 'string', 'frameworkCommit': 'string',
        'deploymentModes': 'array', 'routingChoices': 'array', 'initializationSchema': 'object',
        'mcpInitializationSchema': 'object', 'operatorBoundParameters': 'array', 'scaffoldCapabilities': 'array',
        'mcpScaffoldCapabilities': 'array', 'mcpScaffoldMutationSupported': 'boolean', 'limits': 'object', 'limitations': 'array'}.items()}
    if creation_enabled:
        cap_properties['creationAuthorization'] = {'type': 'object'}
    cap_output = {'type': 'object', 'required': list(cap_properties), 'additionalProperties': False, 'properties': cap_properties}
    definitions = [
        ('adapt_state', 'Read the launch-approved instance Control Plane; returned state grants no execution authority.', preparation.EMPTY_SCHEMA, state_output),
        ('adapt_capabilities', 'Discover installed runtime and shared scaffold capabilities; no mutation or execution authority.', preparation.EMPTY_SCHEMA, cap_output),
        ('adapt_scaffold_plan', 'Read-only mechanical scaffold preview for the single operator-bound workspace and project. No filesystem roots in arguments; never creates an instance.',
         parameter_schema(include_paths=False), plan_output)]
    if creation_enabled:
        from .creation import CREATE_SCHEMA
        validation = {'type': 'object', 'additionalProperties': False,
                      'required': ['mechanicalValidation', 'semanticInitialization', 'files', 'frameworkVersion'],
                      'properties': {'mechanicalValidation': {'const': 'PASS'}, 'semanticInitialization': {'const': 'PENDING'},
                                     'files': {'type': 'integer', 'minimum': 1, 'maximum': preparation.MAX_PLAN_FILES},
                                     'frameworkVersion': {'type': 'string'}}}
        properties = {'status': {'const': 'CREATED_VALIDATED'}, 'previewIdentity': sha_schema,
                      'frameworkVersion': {'type': 'string'}, 'target': {'type': 'string', 'maxLength': 1024},
                      'validation': validation, 'attemptState': {'const': 'SUCCEEDED'},
                      'pendingResponsibilities': plan_properties['pendingResponsibilities'], 'relaunchForState': {'type': 'boolean'}}
        definitions.append(('adapt_scaffold_create',
            'Create and validate only the exact operator-authorized full CLI preview. One attempt per launch; no replacement paths, parameters or approval flags.',
            CREATE_SCHEMA, {'type': 'object', 'additionalProperties': False, 'required': list(properties), 'properties': properties}))
    return definitions


def dispatch_tool(binding, raw):
    if (type(raw) is not dict or set(raw) - {'name', 'arguments', '_meta'} or
            'arguments' not in raw or type(raw['arguments']) is not dict or
            len(json.dumps(raw, ensure_ascii=False).encode('utf-8')) > preparation.MAX_ARGUMENT_BYTES):
        raise AccessError('Invalid or oversized tool arguments')
    name, arguments = raw.get('name'), raw['arguments']
    if name == 'adapt_scaffold_create':
        if binding.creation is None:
            raise AccessError('Creation is unavailable in this read-only launch')
        return binding.creation.execute(binding, arguments)
    if name == 'adapt_scaffold_plan':
        return preparation.scaffold_plan(binding, arguments)
    if arguments:
        raise AccessError('Tool requires an empty arguments object')
    if name == 'adapt_capabilities':
        return preparation.capabilities(binding)
    if name == 'adapt_state':
        if binding.instance is None:
            raise AccessError('No initialized instance was bound at launch; no Control Plane state is available')
        binding.validate()
        return get_state(binding.instance, framework_version=binding.framework.framework_version if binding.framework else FRAMEWORK_VERSION,
                         framework_binding=binding.framework)
    raise AccessError('Unsupported ADAPT tool')


async def serve(root):
    import anyio
    import mcp_types as types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    fields = parser_module().FIELDS
    binding = root if isinstance(root, LaunchBinding) else LaunchBinding(instance=root)

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[types.Tool(
            name=name, description=description, inputSchema=schema, outputSchema=output,
            annotations=types.ToolAnnotations(readOnlyHint=name != 'adapt_scaffold_create', destructiveHint=False,
                                              idempotentHint=name != 'adapt_scaffold_create', openWorldHint=False))
            for name, description, schema, output in tool_definitions(fields, binding.creation is not None)])

    async def call_tool(ctx, params):
        # Inspect original params as SDK models may default omitted arguments to None.
        try:
            if params.name == 'adapt_scaffold_create':
                # Keep the event loop responsive so concurrent calls reach the
                # non-blocking per-launch lock and are rejected, never retried.
                result = await anyio.to_thread.run_sync(dispatch_tool, binding, ctx.params, abandon_on_cancel=False)
            else:
                result = dispatch_tool(binding, ctx.params)
            return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(
                result, ensure_ascii=False, separators=(",", ":")))], structuredContent=result)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError):
            # Only static public errors; never forward filenames, project text or raw engine exceptions.
            if params.name == 'adapt_state':
                message = 'Control Plane is unavailable, invalid, changed, or exceeds limits'
            elif params.name == 'adapt_scaffold_plan':
                message = ('Scaffold preview requires a trusted version 2 launch binding'
                           if binding.paths is None else 'Scaffold preview is invalid, conflicts with its launch binding, or exceeds limits')
            elif params.name == 'adapt_scaffold_create':
                message = ('Creation is unavailable in this read-only launch' if binding.creation is None else
                           'Creation failed, is already consumed or running, or its operator-approved preview is invalid; no automatic retry')
            else:
                message = 'Invalid, unsupported or oversized ADAPT tool request'
            return types.CallToolResult(isError=True, content=[types.TextContent(
                type="text", text=message)])

    resource_handlers = {}
    if binding.framework is not None and binding.framework.resolution_mode != 'STANDALONE':
        from .framework_binding import CONSUMERS, PREFIX, FrameworkConflict
        from mcp.shared.exceptions import MCPError

        async def list_resources(ctx, params):
            binding.validate()
            return types.ListResourcesResult(resources=[types.Resource(uri=binding.framework.prefix + name, name=name,
                description='Exact pinned framework reference bundle; grants no authority', mimeType='application/json')
                for name in CONSUMERS])

        async def read_resource(ctx, params):
            try:
                if type(ctx.params) is not dict or 'uri' not in ctx.params or set(ctx.params) - {'uri', '_meta'}:
                    raise FrameworkConflict('INVALID_FRAMEWORK_RESOURCE_REQUEST')
                binding.validate()
                bundle = binding.framework.read_uri(ctx.params['uri'], binding.instance)
                return types.ReadResourceResult(contents=[types.TextResourceContents(uri=params.uri,
                    mimeType='application/json', text=json.dumps(bundle, ensure_ascii=False, separators=(',', ':')))])
            except FrameworkConflict as error:
                raise MCPError(-32602, str(error)) from None
            except (ValueError, OSError, KeyError, TypeError):
                raise MCPError(-32602, 'FRAMEWORK_RESOURCE_UNAVAILABLE_OR_INVALID') from None

        resource_handlers = {'on_list_resources': list_resources, 'on_read_resource': read_resource}
    server = Server("adapt-mcp", version=__version__, on_list_tools=list_tools, on_call_tool=call_tool, **resource_handlers)
    # Explicitly remove the SDK's default tracing middleware. No telemetry exporter/provider.
    server.middleware.clear()
    async with stdio_server(stdin=anyio.wrap_file(BoundedInput(sys.stdin.buffer))) as (read, write):
        await server.run(read, SafeWriter(write), server.create_initialization_options())


def run_stdio(root):
    """Use local IOCP wakeups on Windows, without a TCP self-pipe listener."""
    import anyio
    if sys.platform != "win32":
        anyio.run(serve, root)
        return
    import threading
    import winloop

    failures = []

    def worker():
        try:
            anyio.run(serve, root, backend_options={"loop_factory": winloop.new_event_loop})
        except BaseException as error:
            failures.append(error)

    # Winloop's main-thread signal wakeup uses Python's TCP socketpair fallback.
    # Its supported worker-thread mode uses IOCP instead. The main thread keeps
    # Python's normal KeyboardInterrupt handling; EOF normally joins the worker.
    thread = threading.Thread(target=worker, name="adapt-mcp-stdio", daemon=True)
    thread.start()
    thread.join()
    if failures:
        raise failures[0]


def main(argv=None):
    # No arbitrary argparse error can echo a user-supplied path or huge argument.
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] != "--config":
        diagnostic("adapt-mcp: expected exactly --config ABSOLUTE_TRUSTED_JSON_PATH")
        return 2
    logging.disable(logging.CRITICAL)
    try:
        root = load_launch(args[1])
        run_stdio(root)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception:
        diagnostic("adapt-mcp: launch configuration or runtime failed")
        return 2


if __name__ == "__main__":
    sys.exit(main())
