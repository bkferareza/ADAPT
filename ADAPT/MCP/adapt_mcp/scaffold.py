"""Shared deterministic mechanical initialization for CLI and authorized MCP.

Operator inputs are declarations, not authenticated human approval. Semantic
discovery, extraction and Director decisions remain explicitly pending.
"""
import argparse
import contextlib
from datetime import date
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys

from .access import canonical_path, read_exact, reject_links
from .framework_resources import FrameworkResources, ResourceError, FRAMEWORK_VERSION, FRAMEWORK_COMMIT

MODES = ('MODE_A_EXISTING_SOLUTION', 'MODE_B_REQUIREMENTS_ONLY')
ROUTING = ('PROTECTED_DEFAULT', 'DUAL_WRITE')
PATH_PARAMETERS = frozenset({'workspace', 'target', 'projectDirectory', 'document'})
PARAMETER_PROPERTIES = {name: {'type': 'string', 'minLength': 1, 'maxLength': 1024}
                        for name in (*sorted(PATH_PARAMETERS), 'projectName', 'projectType',
                                     'deploymentMode', 'routingMode', 'date', 'typeJustification')}
PARAMETER_PROPERTIES['deploymentMode'] = {**PARAMETER_PROPERTIES['deploymentMode'], 'enum': list(MODES)}
PARAMETER_PROPERTIES['routingMode'] = {**PARAMETER_PROPERTIES['routingMode'], 'enum': list(ROUTING)}
PARAMETER_PROPERTIES['date'] = {**PARAMETER_PROPERTIES['date'], 'pattern': r'^\d{4}-\d{2}-\d{2}$'}
PARAMETERS = frozenset(PARAMETER_PROPERTIES)
MAX_ENTRIES = 10000
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_INVENTORY_BYTES = 64 * 1024 * 1024
MAX_PREVIEW_BYTES = 2 * 1024 * 1024
CP = '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
REPORT = 'STARTUP.md'
OWNER = '.adapt-operations/OWNER.json'
EXCLUDED = {'00_FRAMEWORK/ARTIFACT_STANDARDS.md', '15_COMMANDS_AND_DRIVERS/COMMAND_SYNTAX.md'}
PENDING = ['Project-document extraction and review; no source truth promoted',
           'Director designation and intake; no approvals or workcell assignments',
           'Technical decisions and missing facts require human/AI review']


def parameter_schema(include_paths=True):
    keys = PARAMETERS if include_paths else PARAMETERS - PATH_PARAMETERS
    return {'type': 'object', 'properties': {key: dict(PARAMETER_PROPERTIES[key]) for key in sorted(keys)},
            'required': sorted(keys), 'additionalProperties': False}


def pending_responsibilities(mode):
    return PENDING + (['MODE_A semantic discovery and candidate-truth review remain pending; file hashes are observations only']
                      if mode == MODES[0] else [])


def validate_fields(supplied, include_paths=True):
    keys = PARAMETERS if include_paths else PARAMETERS - PATH_PARAMETERS
    need(type(supplied) is dict and set(supplied) == keys, 'Missing or unexpected initialization parameters')
    need(all(isinstance(value, str) and value.strip() == value and value and len(value) <= 1024
             and not any(c in value for c in ['\r', '\n', '\x00', '|', '{{', '}}'])
             for value in supplied.values()), 'Invalid or unresolved initialization parameter')
    need(supplied['deploymentMode'] in MODES and supplied['routingMode'] in ROUTING, 'Unsupported mode')
    need(date.fromisoformat(supplied['date']).isoformat() == supplied['date'], 'Invalid initialization date')


class ScaffoldError(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise ScaffoldError(reason)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_reference(value):
    need(isinstance(value, str) and value and '\\' not in value and ':' not in value
         and not value.startswith('/') and all(part not in {'', '.', '..'} and
         not part.endswith((' ', '.')) for part in value.split('/')), 'Unsafe resource path')
    return value


def snapshot(root, omit=None):
    """Bounded read-only inventory, including identity and directories. No links."""
    result = {}
    total = 0
    def visit(path):
        nonlocal total
        reject_links(path)
        info = path.lstat()
        reference = path.relative_to(root).as_posix()
        need(len(result) < MAX_ENTRIES, 'Workspace inventory exceeds 10000 entries')
        if path == omit:
            return
        if stat.S_ISDIR(info.st_mode):
            result[reference] = ['directory', info.st_dev, info.st_ino]
            for child in sorted(path.iterdir()):
                visit(child)
        else:
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Unsupported workspace file')
            data = read_exact(path, MAX_FILE_BYTES)
            total += len(data)
            need(total <= MAX_INVENTORY_BYTES, 'Workspace inventory exceeds 64 MiB')
            result[reference] = ['file', info.st_dev, info.st_ino, info.st_mtime_ns, sha(data)]
    visit(root)
    return result


@contextlib.contextmanager
def hold_directory(path):
    """Windows ancestor handles prohibit rename while creating exclusively.

    POSIX path-based writes are intentionally unavailable in this first slice.
    """
    need(os.name == 'nt', 'Scaffold creation is qualified on Windows only')
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    handles = []
    try:
        for item in reversed((path, *path.parents)):
            reject_links(item)
            handle = create(str(item), 0x80, 3, None, 3, 0x02200000, None)
            need(handle != ctypes.c_void_p(-1).value, 'Cannot hold output directory safely')
            handles.append(handle)
            buffer = ctypes.create_unicode_buffer(32768)
            length = kernel.GetFinalPathNameByHandleW(handle, buffer, len(buffer), 0)
            actual = buffer.value.removeprefix('\\\\?\\')
            need(length and length < len(buffer) and os.path.normcase(actual.rstrip('\\')) ==
                 os.path.normcase(str(item).rstrip('\\')), 'Output directory identity changed')
            reject_links(item)
        yield
    finally:
        for handle in reversed(handles):
            kernel.CloseHandle(handle)


class Scaffold:
    """One engine shared by preview, explicit CLI create and validation."""
    def __init__(self, resources=None, *, framework_version=FRAMEWORK_VERSION,
                 resource_resolution='STANDALONE', framework_use=None):
        self.framework_version = framework_version
        self.selection = None
        directory = 'scaffold_data'
        if framework_version != FRAMEWORK_VERSION:
            from .shared_instance import selection
            from .framework_v12_identity import FW0012_VERSION
            need(framework_version == FW0012_VERSION, 'Unsupported framework version')
            self.selection = selection(resource_resolution, framework_use)
            directory = 'fw0012_data'
        else:
            need(resource_resolution == 'STANDALONE' and framework_use is None, 'FW-0011 arrangement is unchanged')
        self.resources = Path(resources) if resources is not None else Path(__file__).with_name(directory)

    def omissions(self):
        if self.selection is not None and self.selection['resolutionMode'] == 'SHARED_RUNTIME':
            from .shared_instance import OMISSIONS
            return set(OMISSIONS)
        return set()

    def templates(self):
        try:
            resolver = FrameworkResources(self.framework_version, _resource_root=self.resources)
            files, manifest = resolver.materialization_sources()
        except ResourceError as error:
            raise ScaffoldError(str(error)) from None
        versions = re.findall(r'^Current Framework Version: (ADAPT-FW-\d{4})$',
                              files['FRAMEWORK_LEARNING_REGISTER.md'].decode('utf-8'), re.M)
        need(versions == [self.framework_version], 'Framework version declaration mismatch')
        inventory = json.loads(files['TOOLS/supporting_modules/instance_inventory.json'])
        tooling = json.loads(files['TOOLS/MANIFEST.json'])
        required = set(inventory['files']) | {'TOOLS/' + p for p in tooling['files']} | set(tooling['instance_files'])
        starters = {name.removeprefix('CANONICAL_STARTERS/'): data for name, data in files.items()
                    if name.startswith('CANONICAL_STARTERS/')}
        payload = {**starters, **{'TOOLS/' + name: files['TOOLS/' + name] for name in tooling['files']},
                   **{name: files[name] for name in tooling['instance_files']},
                   'TOOLS/MANIFEST.json': files['TOOLS/MANIFEST.json']}
        if self.selection is not None:
            payload['.adapt-framework.json'] = encoded(self.selection)
        omitted = self.omissions()
        for name in omitted:
            payload.pop(name)
        need(required - omitted <= set(payload), 'CANONICAL_STARTER_MISSING')
        for name in payload:
            safe_reference(name)
        directories = set(inventory['directories']) | {'.adapt-operations'}
        for name in payload:
            directories.update(p.as_posix() for p in Path(name).parents if p.as_posix() != '.')
        for name in directories:
            safe_reference(name)
        identity = sha(encoded(manifest if self.selection is None else {'manifest': manifest, 'selection': self.selection}))
        return files, payload, sorted(directories), identity

    def parameters(self, supplied):
        validate_fields(supplied)
        workspace = canonical_path(supplied['workspace'])
        need(workspace.is_dir(), 'Authorized workspace is not a directory')
        raw = supplied['target']
        target = Path(raw)
        # Reuse the existing launch-path validator even when the final directory is absent.
        need(target.is_absolute() and target.name and target.name not in {'.', '..'}
             and not any(c in target.name for c in '<>:"?*~')
             and not re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?', target.name)
             and not any(p in {'.', '..'} or p.casefold() == '.git' or p.endswith((' ', '.'))
                         for p in raw.replace('\\', '/').split('/') if p), 'Unsafe target path')
        need(canonical_path(str(target.parent)) == workspace and target != workspace,
             'Target must be a direct child of the explicitly authorized workspace')
        need(os.path.normcase(str(target.resolve())) == os.path.normcase(str(target)), 'Target alias is unsupported')
        reject_links(target, missing_ok=True)
        if target.exists():
            canonical_path(raw)
            need(target.is_dir(), 'Target is not a directory')
        project = canonical_path(supplied['projectDirectory'])
        document = canonical_path(supplied['document'])
        need(project.is_dir() and document.is_file() and document.is_relative_to(project), 'Document must be within the explicit project directory')
        need(not target.is_relative_to(project) and not project.is_relative_to(target), 'Project and instance must be separate')
        need(not target.is_relative_to(self.resources.resolve()) and not self.resources.resolve().is_relative_to(target), 'Framework resource target is unauthorized')
        for directory in ('scaffold_data', 'fw0012_data'):
            protected = Path(__file__).with_name(directory).resolve()
            need(not target.is_relative_to(protected) and not protected.is_relative_to(target), 'Framework resource target is unauthorized')
        if supplied['projectType'] not in {'Web App', 'Mobile App', 'API Service', 'Data Pipeline', 'Mixed'}:
            need(supplied['typeJustification'] != 'NONE', 'Free-form project type requires justification')
        # Canonicalize the declared paths; CLI plans contain these exact bindings.
        result = dict(supplied)
        result.update(workspace=str(workspace), target=str(target), projectDirectory=str(project), document=str(document))
        return result

    def inputs(self, params):
        project = Path(params['projectDirectory'])
        observed = snapshot(project)
        document = Path(params['document']).relative_to(project).as_posix()
        source_files = [name for name, item in observed.items() if item[0] == 'file'
                        and name != document and '.git' not in Path(name).parts]
        expected = MODES[0] if source_files else MODES[1]
        need(params['deploymentMode'] == expected, 'Declared deployment mode does not match project file presence')
        return {'documentSha256': observed[document][-1],
                'projectFiles': {name: item[-1] for name, item in observed.items()
                                 if item[0] == 'file' and '.git' not in Path(name).parts}}

    def render(self, params, inputs):
        files, payload, directories, identity = self.templates()
        state = dict(zip((
            'ProjectName', 'ProjectType', 'DeploymentMode', 'RoutingMode', 'InitializationMode',
            'SourceTruthVersion', 'ActiveMilestone', 'ActiveCycle', 'ActiveHandoff', 'CurrentAuthority',
            'ExecutionReadiness', 'CurrentPhase', 'ActiveWorkcell', 'Blocked', 'ActiveBlockers',
            'ActiveGaps', 'LastAction', 'LastContextDelta', 'NextExpectedAction', 'LastConsolidatedAt', 'Notes'), (
            params['projectName'], params['projectType'], params['deploymentMode'], params['routingMode'],
            'FULL_EXTERNAL_ADAPT_INSTANCE_SCAFFOLD', 'NONE', 'NONE', 'NONE', 'NONE', 'Director Lane',
            'NEEDS_PLANNING', 'INITIALIZED', 'NONE', 'NO', 'NONE', 'GAP-T11-001',
            'Mechanical scaffold ' + params['date'] + '; semantic initialization pending; STARTUP.md',
            'NONE', 'Run Director intake', 'NEVER',
            'Mechanical scaffold only; extraction/discovery review pending. Type justification: ' + params['typeJustification'])))
        substitutions = [('PROJECT', 'PROJECT_NAME', params['projectName']),
                         ('VERSION', 'ADAPT_VERSION', self.framework_version),
                         ('INITIALIZED', 'INITIALIZATION_DATE', params['date']),
                         ('LAST_UPDATED', 'DATE', params['date'])]
        for name, data in list(payload.items()):
            if not name.endswith('.md') or name in EXCLUDED or not ('CANONICAL_STARTERS/' + name in files):
                continue
            lines = data.decode('utf-8').splitlines(keepends=True)
            for index in range(min(8, len(lines))):
                for key, token, value in substitutions:
                    if lines[index].startswith(key + ':'):
                        lines[index] = lines[index].replace('{{' + token + '}}', value)
            payload[name] = ''.join(lines).encode('utf-8')
        plane = payload[CP].decode('utf-8')
        for key, value in state.items():
            plane, count = re.subn(r'^\| ' + key + r' \| .*? \|$', lambda _: f'| {key} | {value} |', plane, flags=re.M)
            need(count == 1, 'Incompatible control-plane template')
        need('{{' not in plane.partition('## Allowed Values')[0], 'Unresolved required control-plane placeholder')
        payload[CP] = plane.encode('utf-8')
        guard = '07_GUARDRAILS/SCOPE_GUARDRAIL.md'
        need(b'{{ROUTING_MODE}}' in payload[guard], 'Incompatible scope template')
        payload[guard] = payload[guard].replace(b'{{ROUTING_MODE}}', params['routingMode'].encode('utf-8'))
        def row(reference, cells):
            text = payload[reference].decode('utf-8')
            need('\n<!-- EXAMPLE:' in text, 'Incompatible register template')
            payload[reference] = text.replace('\n<!-- EXAMPLE:', '\n| ' + ' | '.join(cells) + ' |\n<!-- EXAMPLE:', 1).encode('utf-8')
        row('01_SOURCE_TRUTH/OPEN_QUESTIONS.md', ['OQ-001', 'Review project input and complete extraction/discovery; which facts and decisions remain unresolved?',
            'Director Lane', 'HIGH', 'STARTUP.md', 'NONE', 'OPEN', 'NONE', 'NONE'])
        row('02_DIRECTOR_LANE/GAP_REGISTER.md', ['GAP-T11-001', 'GAP-T11 Context Gap', 'BLOCKING', 'Semantic initialization pending',
            'Mechanical generation does not extract requirements or certify discovery completeness', 'Director Lane', params['date'],
            'Director intake', 'Director Lane', params['date'], 'OPEN', 'NONE', 'NONE'])
        log = '01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md'
        payload[log] += ('\nProject document: ' + params['document'] + '\nSHA256: ' + inputs['documentSha256'] +
                         '\nExtraction/review pending; not promoted source truth.\n').encode('utf-8')
        pending = pending_responsibilities(params['deploymentMode'])
        report = {'schemaVersion': 1, 'status': 'MECHANICAL_SCAFFOLD_COMPLETE_SEMANTIC_INITIALIZATION_PENDING',
                  'frameworkVersion': self.framework_version, 'frameworkCommit': FrameworkResources(self.framework_version).framework_commit,
                  'templateIdentity': identity, 'parameters': params, 'inputs': inputs, 'pending': pending,
                  'nextCommand': 'Run Director intake', 'sourceMutation': 'NO', 'sourceTruthVersion': 'NONE'}
        payload[REPORT] = ('# ADAPT Startup / Initialization Report\n\nMechanical generation only. No semantic completion, approvals or source promotion claimed.\n\n```json\n' +
                           json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n```\n').encode('utf-8')
        for name, data in payload.items():
            if name in EXCLUDED or 'CANONICAL_STARTERS/' + name not in files:
                continue
            for line in data.decode('utf-8').splitlines()[:8]:
                for key, token, _ in substitutions:
                    need(not (line.startswith(key + ':') and '{{' in line), 'Unresolved required header placeholder')
        return payload, directories, identity

    def preview(self, supplied):
        params = self.parameters(supplied)
        inputs = self.inputs(params)
        payload, directories, identity = self.render(params, inputs)
        workspace, target = Path(params['workspace']), Path(params['target'])
        before = snapshot(workspace)
        conflicts = sorted(p.relative_to(target).as_posix() for p in target.iterdir()) if target.exists() else []
        plan = {'schemaVersion': 1, 'frameworkVersion': self.framework_version, 'parameters': params,
                'templateIdentity': identity, 'inputs': inputs, 'before': before,
                'inventory': {name: sha(data) for name, data in sorted(payload.items())},
                'directories': directories, 'conflicts': conflicts, 'canProceed': not conflicts}
        if self.selection is not None:
            plan['frameworkSelection'] = self.selection
        need(len(encoded(plan)) < MAX_PREVIEW_BYTES, 'Preview exceeds 2 MiB; use a narrower authorized workspace')
        return {**plan, 'planSha256': sha(encoded(plan))}

    def validate(self, supplied, inputs=None, creating=False):
        params = self.parameters(supplied)
        target = Path(params['target'])
        startup = read_exact(target / REPORT, 256 * 1024).decode('utf-8')
        receipt = json.loads(startup.split('```json\n', 1)[1].split('\n```', 1)[0])
        need(receipt['parameters'] == params, 'Initialization parameters differ from receipt')
        payload, directories, _ = self.render(params, receipt['inputs'] if inputs is None else inputs)
        actual = snapshot(target)
        expected_names = set(payload) | set(directories) | {'.'}
        if creating:
            expected_names |= {'.adapt-operations', OWNER}
        need(set(actual) == expected_names, 'Missing/unexpected scaffold artifacts or incomplete initialization')
        for name, data in payload.items():
            need(actual[name][0] == 'file' and actual[name][-1] == sha(data), 'Generated artifact mismatch: ' + name)
        for name in directories:
            need(actual[name][0] == 'directory', 'Missing required scaffold directory')
        # Reuse the original manifest, contract and tooling verifier unchanged.
        spec = importlib.util.spec_from_file_location('_adapt_scaffold_distribution', self.resources / 'VALIDATION/distribute_tools.py')
        distribution = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(distribution)
        distribution.distribute(self.resources, target, verify=True)
        return {'mechanicalValidation': 'PASS', 'semanticInitialization': 'PENDING',
                'files': len(payload), 'frameworkVersion': self.framework_version}

    def create(self, plan, supplied):
        need(isinstance(plan, dict) and plan.get('canProceed') is True, 'Preview cannot proceed')
        current = self.preview(supplied)
        need(current == plan, 'Stale or altered preview; prepare a new preview')
        params = current['parameters']
        target, workspace = Path(params['target']), Path(params['workspace'])
        payload, directories, _ = self.render(params, current['inputs'])
        with contextlib.ExitStack() as stack:
            stack.enter_context(hold_directory(workspace))
            need(self.preview(supplied) == plan, 'Target changed before creation')
            if not target.exists():
                target.mkdir()
            stack.enter_context(hold_directory(target))
            need(not any(target.iterdir()), 'Target changed before ownership claim')
            metadata = target / '.adapt-operations'
            metadata.mkdir()
            stack.enter_context(hold_directory(metadata))
            # The existing M01 guard rejects any OWNER, including this deliberately
            # unsupported initialization kind. No typed recovery authority is claimed.
            with (target / OWNER).open('xb') as stream:
                stream.write(encoded({'kind': 'SCAFFOLD_INITIALIZATION', 'planSha256': current['planSha256'],
                                      'recovery': 'STOP; retain partial target and external preview; no automatic repair'}))
                stream.flush()
                os.fsync(stream.fileno())
            for name in sorted(directories, key=lambda item: (len(Path(item).parts), item)):
                if name == '.adapt-operations':
                    continue
                path = target / name
                path.mkdir()
                stack.enter_context(hold_directory(path))
            # Exclusive creation throughout; control plane is written after other artifacts.
            for name in [p for p in sorted(payload) if p != CP] + [CP]:
                path = target / name
                reject_links(path, missing_ok=True)
                with path.open('xb') as stream:
                    stream.write(payload[name])
                    stream.flush()
                    os.fsync(stream.fileno())
            result = self.validate(params, inputs=current['inputs'], creating=True)
            expected = {key: value for key, value in current['before'].items()
                        if key != target.name and not key.startswith(target.name + '/')}
            need(snapshot(workspace, omit=target) == expected, 'Workspace changed during initialization')
            (target / OWNER).unlink()
        return result


def engine_for(selection=None):
    if selection is None:
        return Scaffold()
    from .framework_binding import FrameworkBinding
    from .framework_v12_identity import FW0012_VERSION
    binding = FrameworkBinding.load(selection)
    need(binding.framework_version == FW0012_VERSION, 'Explicit FW-0012 scaffold selection required')
    return Scaffold(framework_version=binding.framework_version, resource_resolution=binding.resolution_mode,
                    framework_use=binding.framework_use)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['preview', 'create', 'validate'])
    parser.add_argument('--parameters', required=True, help='Explicit initialization parameters JSON')
    parser.add_argument('--preview', help='Previously saved preview JSON, required for create')
    parser.add_argument('--framework-version', default=FRAMEWORK_VERSION)
    parser.add_argument('--resource-resolution', choices=['STANDALONE', 'SHARED_RUNTIME'], default='STANDALONE')
    parser.add_argument('--framework-use')
    args = parser.parse_args(argv)
    try:
        params = json.loads(read_exact(canonical_path(args.parameters), 32 * 1024))
        engine = Scaffold(framework_version=args.framework_version, resource_resolution=args.resource_resolution,
                          framework_use=args.framework_use)
        if args.command == 'preview':
            result = engine.preview(params)
        elif args.command == 'create':
            need(args.preview is not None, 'Creation requires a saved validated preview')
            plan = json.loads(read_exact(canonical_path(args.preview), 2 * 1024 * 1024))
            result = engine.create(plan, params)
        else:
            result = engine.validate(params)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as error:
        print(json.dumps({'status': 'FAIL', 'error': str(error)[:512]}, ensure_ascii=True), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
