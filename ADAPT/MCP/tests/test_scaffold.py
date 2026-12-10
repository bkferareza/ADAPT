"""Installed foundation acceptance; expected artifacts come from the FW contract.

Set ADAPT_M02_EVIDENCE to a disposable workspace evidence directory. Failed
fixtures are deliberately retained. No generated instance is its own oracle.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import queue
import subprocess
import sys
import threading
import unittest
import uuid
from unittest.mock import patch

from adapt_mcp.scaffold import Scaffold, ScaffoldError, CP, OWNER
from adapt_mcp.server import get_state
from adapt_mcp.access import RootBinding

CONTRACT = Path(__file__).resolve().parents[2] / 'TOOLS/supporting_modules/instance_inventory.json'
EXPECTED_FIELDS = ('ProjectName', 'ProjectType', 'DeploymentMode', 'RoutingMode', 'InitializationMode',
    'SourceTruthVersion', 'ActiveMilestone', 'ActiveCycle', 'ActiveHandoff', 'CurrentAuthority',
    'ExecutionReadiness', 'CurrentPhase', 'ActiveWorkcell', 'Blocked', 'ActiveBlockers', 'ActiveGaps',
    'LastAction', 'LastContextDelta', 'NextExpectedAction', 'LastConsolidatedAt', 'Notes')


def contents(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


class InstalledScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M02_EVIDENCE']) / (self.id().split('.')[-1] + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.workspace = self.base / 'authorized'
        self.workspace.mkdir()
        self.project = self.base / 'project'
        self.project.mkdir()
        self.document = self.project / 'requirements.txt'
        self.document.write_text('Operator supplied project input. Extraction requires review.\n', encoding='utf-8')
        self.target = self.workspace / 'First Instance'
        self.parameters = dict(workspace=str(self.workspace), target=str(self.target), projectDirectory=str(self.project),
            document=str(self.document), projectName='Arbitrary Observatory', projectType='API Service',
            deploymentMode='MODE_B_REQUIREMENTS_ONLY', routingMode='PROTECTED_DEFAULT',
            date='2026-12-10', typeJustification='NONE')
        self.engine = Scaffold()

    def cli(self, command, params=None, preview=None):
        parameters = self.base / ('parameters-' + uuid.uuid4().hex + '.json')
        parameters.write_text(json.dumps(params or self.parameters), encoding='utf-8')
        args = [str(Path(sys.executable).with_name('adapt-scaffold.exe')), command, '--parameters', str(parameters)]
        if preview is not None:
            plan = self.base / ('preview-' + uuid.uuid4().hex + '.json')
            plan.write_text(json.dumps(preview), encoding='utf-8')
            args += ['--preview', str(plan)]
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        return subprocess.run(args, cwd=self.base, env=env, capture_output=True, text=True, encoding='utf-8', timeout=60)

    def test_T01_T02_first_installed_vertical_slice(self):
        before = contents(self.base)
        plan = self.engine.preview(self.parameters)
        self.assertEqual(before, contents(self.base))
        self.assertFalse(self.target.exists())
        expected = set(json.loads(CONTRACT.read_text('utf-8'))['files']) | {
            'TOOLS/governed_write.py', 'TOOLS/supporting_modules/operation_guard.py',
            'TOOLS/supporting_modules/guarded_operations.py', 'TOOLS/supporting_modules/source_promotion.py',
            'TOOLS/supporting_modules/intake_transition.py', 'STARTUP.md'}
        self.assertEqual(set(plan['inventory']), expected)
        self.assertEqual(plan['frameworkVersion'], 'ADAPT-FW-0011')
        self.assertTrue(plan['canProceed'])
        preview = self.cli('preview')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(json.loads(preview.stdout), plan)
        self.assertFalse(self.target.exists())
        result = self.cli('create', preview=plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['mechanicalValidation'], 'PASS')
        self.assertEqual(contents(self.target), plan['inventory'])
        self.assertEqual(self.cli('validate').returncode, 0)

    def test_T03_T04_T05_arbitrary_identity_targets_and_determinism(self):
        first = self.engine.preview(self.parameters)
        self.engine.create(first, self.parameters)
        for name, project_name in [('Another Target', 'Different Hydrology'), ('Third', 'Arbitrary Observatory')]:
            params = {**self.parameters, 'target': str(self.workspace / name), 'projectName': project_name}
            plan = self.engine.preview(params)
            self.assertEqual(self.cli('create', params, plan).returncode, 0)
            self.assertEqual(contents(Path(params['target'])), plan['inventory'])
        # Instance-specific report records exact target path; other bytes depend only on declared inputs.
        third = contents(self.workspace / 'Third')
        self.assertEqual({k: v for k, v in contents(self.target).items() if k != 'STARTUP.md'},
                         {k: v for k, v in third.items() if k != 'STARTUP.md'})
        self.assertIn('VERSION: ADAPT-FW-0011', (self.target / '00_FRAMEWORK/ADAPT_FRAMEWORK.md').read_text('utf-8'))

    def test_unicode_identity_and_empty_target(self):
        self.target.mkdir()
        params = {**self.parameters, 'projectName': '\u6cb3\u5ddd Observatory \u03b1'}
        plan = self.engine.preview(params)
        self.assertEqual(self.cli('create', params, plan).returncode, 0)
        self.assertIn(params['projectName'], (self.target / CP).read_text('utf-8'))

    def test_T02_T03_two_independent_git_repositories(self):
        for name in ['Aster', 'Boreal']:
            project = self.base / (name + '-repository')
            project.mkdir()
            initialized = subprocess.run(['git', 'init', str(project)], capture_output=True, text=True, timeout=30)
            self.assertEqual(initialized.returncode, 0, initialized.stderr)
            document = project / 'project.md'
            document.write_text('# ' + name + '\nOperator-provided input; extraction pending.\n', encoding='utf-8')
            workspace = self.base / (name + '-output')
            workspace.mkdir()
            target = workspace / 'ADAPT'
            params = {**self.parameters, 'projectDirectory': str(project), 'document': str(document),
                      'projectName': name, 'workspace': str(workspace), 'target': str(target)}
            before = contents(project)
            preview = self.cli('preview', params)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            created = self.cli('create', params, json.loads(preview.stdout))
            self.assertEqual(created.returncode, 0, created.stderr)
            self.assertEqual(self.cli('validate', params).returncode, 0)
            self.assertEqual(before, contents(project))

    def test_T06_both_deployment_and_routing_modes(self):
        for deployment in ['MODE_B_REQUIREMENTS_ONLY', 'MODE_A_EXISTING_SOLUTION']:
            if deployment.startswith('MODE_A'):
                (self.project / 'application.py').write_text('raise NotImplementedError\n')
            for routing in ['PROTECTED_DEFAULT', 'DUAL_WRITE']:
                params = {**self.parameters, 'target': str(self.workspace / (deployment + routing)),
                          'deploymentMode': deployment, 'routingMode': routing}
                self.engine.create(self.engine.preview(params), params)
                plane = (Path(params['target']) / CP).read_text('utf-8')
                self.assertIn('| DeploymentMode | ' + deployment + ' |', plane)
                self.assertIn('| RoutingMode | ' + routing + ' |', plane)

    def test_T07_missing_invalid_and_unresolved_parameters(self):
        cases = [{k: v for k, v in self.parameters.items() if k != 'projectName'}]
        for key, value in [('projectName', ''), ('projectName', '{{NAME}}'), ('projectName', 'bad|cell'),
                           ('routingMode', 'DEFAULT'), ('date', '2026-02-30'), ('deploymentMode', 'MODE_C'),
                           ('deploymentMode', 'MODE_A_EXISTING_SOLUTION'), ('projectType', 'Undeclared free form')]:
            cases.append({**self.parameters, key: value})
        for params in cases:
            with self.subTest(params=params), self.assertRaises((ValueError, OSError)):
                self.engine.preview(params)
        self.assertFalse(self.target.exists())
        params = {**self.parameters, 'projectType': 'Scientific Instrument', 'typeJustification': 'Operator supplied classification'}
        self.assertTrue(self.engine.preview(params)['canProceed'])

    def test_T08_T09_conflicts_and_unrelated_files(self):
        unrelated = self.workspace / 'application.txt'
        unrelated.write_bytes(b'preserve byte for byte\r\n')
        plan = self.engine.preview(self.parameters)
        self.engine.create(plan, self.parameters)
        before = contents(self.workspace)
        conflict = self.engine.preview(self.parameters)
        self.assertFalse(conflict['canProceed'])
        with self.assertRaises(ScaffoldError):
            self.engine.create(conflict, self.parameters)
        self.assertEqual(before, contents(self.workspace))
        self.assertEqual(unrelated.read_bytes(), b'preserve byte for byte\r\n')

    def test_T10_all_preview_bindings_and_replay(self):
        plan = self.engine.preview(self.parameters)
        change = self.workspace / 'changed.txt'
        change.write_text('changed')
        with self.assertRaisesRegex(ScaffoldError, 'Stale'):
            self.engine.create(plan, self.parameters)
        change.unlink()
        for key, value in [('projectName', 'Changed'), ('routingMode', 'DUAL_WRITE'),
                           ('target', str(self.workspace / 'Other'))]:
            with self.subTest(key=key), self.assertRaisesRegex(ScaffoldError, 'Stale'):
                self.engine.create(plan, {**self.parameters, key: value})
        self.document.write_text('changed document')
        with self.assertRaisesRegex(ScaffoldError, 'Stale'):
            self.engine.create(plan, self.parameters)
        plan = self.engine.preview(self.parameters)
        self.engine.create(plan, self.parameters)
        with self.assertRaises(ScaffoldError):
            self.engine.create(plan, self.parameters)

    def test_T11_unauthorized_traversal_junction_and_symlink(self):
        for target in [str(self.base / 'unauthorized'), str(self.workspace / '..' / 'escape'), str(self.project / 'ADAPT')]:
            with self.subTest(target=target), self.assertRaises((ValueError, OSError)):
                self.engine.preview({**self.parameters, 'target': target})
        junction = self.workspace / 'junction'
        result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(junction), str(self.project)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        try:
            with self.assertRaises((ValueError, OSError)):
                self.engine.preview({**self.parameters, 'target': str(junction)})
        finally:
            junction.rmdir()
        link = self.workspace / 'symbolic'
        try:
            link.symlink_to(self.project, target_is_directory=True)
        except OSError as error:
            self.fail('Actual standard-user symlink check unavailable: ' + str(error))
        try:
            with self.assertRaises((ValueError, OSError)):
                self.engine.preview({**self.parameters, 'target': str(link)})
        finally:
            link.unlink()

    def test_T12_interruption_retains_marker_and_blocks_M01(self):
        plan = self.engine.preview(self.parameters)
        with patch.object(self.engine, 'validate', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.engine.create(plan, self.parameters)
        self.assertTrue((self.target / OWNER).is_file())
        info = self.target.stat()
        with self.assertRaises(ValueError):
            get_state(RootBinding(self.target, info.st_dev, info.st_ino))
        with self.assertRaises(ValueError):
            self.engine.validate(self.parameters)
        self.assertFalse(self.engine.preview(self.parameters)['canProceed'])

    def test_T13_T14_conformance_and_M01_exact_state(self):
        self.engine.create(self.engine.preview(self.parameters), self.parameters)
        info = self.target.stat()
        state = get_state(RootBinding(self.target, info.st_dev, info.st_ino))['controlPlane']
        self.assertEqual(tuple(state), EXPECTED_FIELDS)
        self.assertTrue(all(isinstance(value, str) for value in state.values()))
        for key, value in {'SourceTruthVersion': 'NONE', 'CurrentPhase': 'INITIALIZED',
                           'ExecutionReadiness': 'NEEDS_PLANNING', 'ActiveWorkcell': 'NONE',
                           'ActiveGaps': 'GAP-T11-001', 'Blocked': 'NO'}.items():
            self.assertEqual(state[key], value)
        result = subprocess.run([sys.executable, '-B', str(self.target / 'TOOLS/adapt.py'), 'doctor',
                                 '--instance', str(self.target), '--json'], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        startup = (self.target / 'STARTUP.md').read_text('utf-8')
        self.assertIn('SEMANTIC_INITIALIZATION_PENDING', startup)
        self.assertNotIn('Bootstrap Acceptance', startup)
        self.assertFalse((self.target / '02_DIRECTOR_LANE/SYNTHETIC_APPROVAL.json').exists())
        self.assertIn('{{DIRECTOR_IDENTITY}}', (self.target / '02_DIRECTOR_LANE/DIRECTOR_IDENTITY.md').read_text('utf-8'))
        for file in ['REQUIREMENTS_INDEX.md', 'BUSINESS_ITEMS.md', 'ACCEPTANCE_CRITERIA.md']:
            rows = (self.target / '01_SOURCE_TRUTH' / file).read_text('utf-8').splitlines()
            self.assertFalse(any(line.startswith(('| REQ-', '| BI-', '| AC-')) and not line.startswith(('| REQ-ID', '| BI-ID', '| AC-ID')) for line in rows))

    def test_T14_installed_stdio_reads_generated_instance(self):
        self.engine.create(self.engine.preview(self.parameters), self.parameters)
        config = self.base / 'trusted.json'
        config.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.target)}), encoding='utf-8')
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        process = subprocess.Popen([str(Path(sys.executable).with_name('adapt-mcp.exe')), '--config', str(config)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', env=env, cwd=self.base)
        lines = queue.Queue()
        def receive():
            for line in process.stdout:
                lines.put(line)
        threading.Thread(target=receive, daemon=True).start()
        def request(identifier, method, params):
            process.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': identifier, 'method': method, 'params': params}) + '\n')
            process.stdin.flush()
            while True:
                response = json.loads(lines.get(timeout=30))
                if response.get('id') == identifier:
                    return response
        before = contents(self.target)
        try:
            initialized = request(1, 'initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                'clientInfo': {'name': 'm02-installed-acceptance', 'version': '1'}})
            self.assertEqual(initialized['result']['serverInfo']['name'], 'adapt-mcp')
            process.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
            process.stdin.flush()
            tools = request(2, 'tools/list', {})['result']['tools']
            self.assertEqual([tool['name'] for tool in tools], ['adapt_state', 'adapt_capabilities', 'adapt_scaffold_plan'])
            result = request(3, 'tools/call', {'name': 'adapt_state', 'arguments': {}})['result']
            self.assertFalse(result.get('isError', False), result)
            state = result['structuredContent']['controlPlane']
            self.assertEqual(tuple(state), EXPECTED_FIELDS)
            self.assertEqual(state['ProjectName'], 'Arbitrary Observatory')
            self.assertEqual(state['ExecutionReadiness'], 'NEEDS_PLANNING')
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdout.close()
            stderr = process.stderr.read()
            process.stderr.close()
        self.assertEqual(process.returncode, 0, stderr)
        self.assertEqual(before, contents(self.target))

    def test_missing_incompatible_and_altered_templates(self):
        resources = self.base / 'resources'
        shutil.copytree(self.engine.resources, resources)
        engine = Scaffold(resources)
        plan = engine.preview(self.parameters)
        starter = resources / 'CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
        original = starter.read_bytes()
        starter.unlink()
        with self.assertRaises((ValueError, OSError)):
            engine.preview(self.parameters)
        starter.write_bytes(original + b'\nchanged\n')
        with self.assertRaisesRegex(ScaffoldError, 'identity mismatch'):
            engine.create(plan, self.parameters)
        starter.write_bytes(original)
        manifest = resources / 'RESOURCE_MANIFEST.json'
        data = json.loads(manifest.read_text('utf-8'))
        data['frameworkVersion'] = 'ADAPT-FW-0001'
        manifest.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ScaffoldError, 'Incompatible'):
            engine.preview(self.parameters)

    def test_required_placeholder_and_template_semantic_compatibility(self):
        resources = self.base / 'resources'
        shutil.copytree(self.engine.resources, resources)
        engine = Scaffold(resources)
        starter = resources / 'CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
        original = starter.read_bytes()
        manifest = resources / 'RESOURCE_MANIFEST.json'
        data = json.loads(manifest.read_text('utf-8'))
        for altered in [original.replace(b'| ProjectName |', b'| UnknownField |'),
                        original.replace(b'PROJECT: {{PROJECT_NAME}}', b'PROJECT: {{UNRESOLVED}}')]:
            starter.write_bytes(altered)
            data['files']['CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'] = hashlib.sha256(altered).hexdigest()
            manifest.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ScaffoldError, 'template|placeholder'):
                engine.preview(self.parameters)

    def test_T17_observed_standard_user_create_without_network_or_security_calls(self):
        parameters = self.base / 'parameters.json'
        parameters.write_text(json.dumps(self.parameters), encoding='utf-8')
        wrapper = r'''
import sys,json,ctypes
from ctypes import wintypes
sys.dont_write_bytecode=True
events=[];checkout_reads=[]
def audit(event,args):
 if event=='open' and isinstance(args[0],str) and args[0].replace('\\','/').casefold().startswith(sys.argv[2].replace('\\','/').casefold()+'/'):
  checkout_reads.append(args[0])
 if event.startswith('socket.') or event in ['subprocess.Popen','os.system','os.chmod','os.chown']:
  events.append([event,[str(value) for value in args]])
 if event=='ctypes.dlsym' and str(args[-1]) in ['CreateAppContainerProfile','DeleteAppContainerProfile','SetFileSecurityW','SetNamedSecurityInfoW','NetworkIsolationSetAppContainerConfig','ShellExecuteExW','RegSetValueExW']:
  events.append([event,str(args[-1])])
sys.addaudithook(audit)
from adapt_mcp.scaffold import Scaffold
k=ctypes.WinDLL('kernel32',use_last_error=True)
a=ctypes.WinDLL('advapi32',use_last_error=True)
k.GetCurrentProcess.restype=wintypes.HANDLE
a.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
a.GetTokenInformation.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
k.CloseHandle.argtypes=[wintypes.HANDLE]
token=wintypes.HANDLE();elevated=wintypes.DWORD();size=wintypes.DWORD()
assert a.OpenProcessToken(k.GetCurrentProcess(),8,ctypes.byref(token))
try:assert a.GetTokenInformation(token,20,ctypes.byref(elevated),ctypes.sizeof(elevated),ctypes.byref(size))
finally:k.CloseHandle(token)
assert not elevated.value,'Test process is elevated'
params=json.load(open(sys.argv[1],encoding='utf-8'))
engine=Scaffold();plan=engine.preview(params);engine.create(plan,params);result=engine.validate(params)
print(json.dumps({'elevated':bool(elevated.value),'events':events,'validation':result,'checkoutReads':checkout_reads,
 'engine':__import__('adapt_mcp.scaffold',fromlist=['__file__']).__file__,'resources':str(engine.resources)}))
'''
        checkout = Path(__file__).resolve().parents[3]
        result = subprocess.run([sys.executable, '-B', '-c', wrapper, str(parameters), str(checkout)], cwd=self.base,
                                capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        observation = json.loads(result.stdout)
        (self.base / 'runtime-observation.json').write_text(json.dumps(observation, indent=2), encoding='utf-8')
        self.assertFalse(observation['elevated'])
        self.assertEqual(observation['events'], [])
        self.assertEqual(observation['checkoutReads'], [])
        self.assertIn('site-packages', observation['engine'])
        self.assertIn('site-packages', observation['resources'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
