"""Read-only projections of the one shared engine and launch capability scope."""
import json

from . import __version__
from .access import AccessError
from . import scaffold

MAX_ARGUMENT_BYTES = 8192
MAX_PLAN_FILES = 512
MAX_RESULT_BYTES = 128 * 1024
MAX_WIRE_BYTES = 32 * 1024
MAX_WIRE_OUTPUT_BYTES = 512 * 1024
EMPTY_SCHEMA = {'type': 'object', 'properties': {}, 'additionalProperties': False}


def bounded(result):
    if len(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode('utf-8')) > MAX_RESULT_BYTES:
        raise AccessError('Scaffold response exceeds limit')
    return result


def capabilities(binding=None):
    # Validate the installed bundle before advertising its pinned version.
    selection = (binding.selection or (binding.framework.record() if binding.framework and binding.framework.framework_use else None)) if binding else None
    engine = scaffold.engine_for(selection)
    engine.templates()
    creation = binding.creation if binding is not None else None
    result = {
        'runtimeVersion': __version__, 'frameworkVersion': engine.framework_version,
        'frameworkCommit': scaffold.FrameworkResources(engine.framework_version).framework_commit,
        'deploymentModes': list(scaffold.MODES), 'routingChoices': list(scaffold.ROUTING),
        'initializationSchema': scaffold.parameter_schema(),
        'mcpInitializationSchema': scaffold.parameter_schema(include_paths=False),
        'operatorBoundParameters': sorted(scaffold.PATH_PARAMETERS),
        'scaffoldCapabilities': [name for name in ('preview', 'create', 'validate')
                                 if callable(getattr(scaffold.Scaffold, name, None))],
        'mcpScaffoldCapabilities': ['preview', 'create'] if creation is not None else ['preview'],
        'mcpScaffoldMutationSupported': creation is not None,
        'limits': {'toolArgumentsBytes': MAX_ARGUMENT_BYTES, 'requestFrameBytes': MAX_WIRE_BYTES,
                   'previewFiles': MAX_PLAN_FILES, 'structuredResultBytes': MAX_RESULT_BYTES,
                   'responseFrameBytes': MAX_WIRE_OUTPUT_BYTES,
                   'workspaceEntries': scaffold.MAX_ENTRIES, 'workspaceFileBytes': scaffold.MAX_FILE_BYTES,
                   'workspaceTotalBytes': scaffold.MAX_INVENTORY_BYTES, 'cliPreviewBytes': scaffold.MAX_PREVIEW_BYTES},
        'limitations': ['Single operator-controlled binding; no roots in tool arguments',
                        ('One operator-pinned creation attempt per launch; no durable replay ledger'
                         if creation is not None else 'Preview is read-only; creation requires direct operator CLI invocation or a separately enabled launch'),
                        'Absent/empty direct-child target; nonempty targets return conflicts',
                        'Scaffold creation is Windows-only; semantic initialization remains pending',
                        'No automatic recovery, migration, update or OS sandbox guarantee',
                        'Connected AI-client inference traffic is outside MCP server guarantees']}
    if creation is not None:
        result['creationAuthorization'] = creation.info()
    return bounded(result)


def scaffold_plan(binding, arguments):
    if binding.paths is None:
        raise AccessError('Scaffold preview requires a trusted version 2 launch binding')
    scaffold.validate_fields(arguments, include_paths=False)
    binding.validate()
    plan = scaffold.engine_for(binding.selection).preview({**binding.paths, **arguments})
    binding.validate()
    if len(plan['inventory']) > MAX_PLAN_FILES:
        raise AccessError('Scaffold inventory exceeds limit')
    identity = plan['before']['.']
    return bounded({
        'parameters': plan['parameters'], 'frameworkVersion': plan['frameworkVersion'],
        'templateIdentity': plan['templateIdentity'],
        'workspaceIdentity': {'path': plan['parameters']['workspace'], 'device': identity[1], 'inode': identity[2]},
        'fileInventory': plan['inventory'], 'directories': plan['directories'], 'conflicts': plan['conflicts'],
        'pendingResponsibilities': scaffold.pending_responsibilities(arguments['deploymentMode']),
        'previewIdentity': plan['planSha256'], 'canProceed': plan['canProceed'],
        'semanticInitialization': 'PENDING_HUMAN_OR_AI_REVIEW', 'mcpScaffoldMutationSupported': binding.creation is not None})
