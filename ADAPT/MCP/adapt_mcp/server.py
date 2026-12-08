"""One STDIO capability. Trusted launch configuration is the only target input."""

import json
import logging
import sys

# Must precede SDK/parser imports; dependencies never belong inside inspected roots.
sys.dont_write_bytecode = True

from . import __version__
from .access import AccessError, load_root, read_control_plane, read_operation_metadata

MAX_PAYLOAD = 64 * 1024
MAX_PUBLIC_ERROR = 1024
MAX_DIAGNOSTIC = 4096


def parser_module():
    try:
        # The wheel packages the exact shared source under this private name.
        from . import state_reader
        return state_reader
    except ImportError:
        # Source execution uses the sole repository implementation, never target code.
        import importlib.util
        from pathlib import Path
        source = Path(__file__).resolve().parents[2] / "TOOLS/supporting_modules/state_reader.py"
        spec = importlib.util.spec_from_file_location("adapt_mcp_shared_state_reader", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def payload_bytes(state):
    """Wire contract: compact UTF-8 JSON of the inner 21-field controlPlane object."""
    return json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def get_state(root):
    try:
        reader = parser_module()
        metadata_reader = lambda reference: read_operation_metadata(root, reference)
        token = reader.operation_guard.check(root.path, metadata_reader)
        document = read_control_plane(root).decode("utf-8-sig", errors="strict")
        state = reader.parse_state(document)
        if len(payload_bytes(state)) > MAX_PAYLOAD:
            raise AccessError("Control Plane exceeds output limit")
        reader.operation_guard.ensure_unchanged(root.path, token, metadata_reader)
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
            safe = types.JSONRPCError(jsonrpc="2.0", id=item.message.id,
                                      error=types.ErrorData(code=item.message.error.code,
                                                            message="Invalid or unsupported MCP request"))
            item = replace(item, message=safe)
        await self.stream.send(item)

    async def aclose(self):
        await self.stream.aclose()

    async def __aenter__(self):
        await self.stream.__aenter__()
        return self

    async def __aexit__(self, *args):
        return await self.stream.__aexit__(*args)


async def serve(root):
    import mcp_types as types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    fields = parser_module().FIELDS
    schema = {"type": "object", "properties": {}, "additionalProperties": False}
    output = {"type": "object", "required": ["controlPlane"], "additionalProperties": False,
              "properties": {"controlPlane": {"type": "object", "required": list(fields),
                              "additionalProperties": False,
                              "properties": {f: {"type": "string"} for f in fields}}}}

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[types.Tool(
            name="adapt_state", description="Read the launch-approved instance Control Plane; returned state grants no execution authority.",
            inputSchema=schema, outputSchema=output,
            annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                              idempotentHint=True, openWorldHint=False))])

    async def call_tool(ctx, params):
        # Inspect original params as SDK models may default omitted arguments to None.
        raw = ctx.params
        if (params.name != "adapt_state" or not isinstance(raw, dict)
                or set(raw) - {"name", "arguments", "_meta"}
                or "arguments" not in raw or type(raw["arguments"]) is not dict
                or raw["arguments"]):
            return types.CallToolResult(isError=True, content=[types.TextContent(
                type="text", text="Only adapt_state with an empty arguments object is supported")])
        try:
            result = get_state(root)
            return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(
                result, ensure_ascii=False, separators=(",", ":")))], structuredContent=result)
        except AccessError:
            return types.CallToolResult(isError=True, content=[types.TextContent(
                type="text", text="Control Plane is unavailable, invalid, changed, or exceeds limits")])

    server = Server("adapt-mcp", version=__version__, on_list_tools=list_tools, on_call_tool=call_tool)
    # Explicitly remove the SDK's default tracing middleware. No telemetry exporter/provider.
    server.middleware.clear()
    async with stdio_server() as (read, write):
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
        root = load_root(args[1])
        run_stdio(root)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception:
        diagnostic("adapt-mcp: launch configuration or runtime failed")
        return 2


if __name__ == "__main__":
    sys.exit(main())
