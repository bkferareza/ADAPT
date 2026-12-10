"""Installed MCP M02.2 acceptance. Retain disposable fixtures and wire evidence."""
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import unittest
import uuid
from unittest.mock import patch

import jsonschema
from adapt_mcp import __version__, preparation, scaffold, server
from adapt_mcp.access import AccessError
from adapt_mcp.launch import load_launch

TOOLS = ['adapt_state', 'adapt_capabilities', 'adapt_scaffold_plan']


class Session:
    def __init__(self, config, directory, command=None):
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        self.directory = directory
        self.directory.mkdir()
        self.process = subprocess.Popen(command or [sys.executable, '-B', '-I', '-m', 'adapt_mcp', '--config', str(config)],
            cwd=directory, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8')
        self.lines = queue.Queue()
        self.wire = []
        self.counter = 0
        def receive():
            for line in self.process.stdout:
                self.lines.put(line)
            self.lines.put(None)
        self.reader = threading.Thread(target=receive, daemon=True)
        self.reader.start()

    def request(self, method, params):
        self.counter += 1
        message = {'jsonrpc': '2.0', 'id': self.counter, 'method': method, 'params': params}
        self.wire.append({'request': message})
        self.process.stdin.write(json.dumps(message, ensure_ascii=False) + '\n')
        self.process.stdin.flush()
        while True:
            line = self.lines.get(timeout=40)
            if line is None:
                raise AssertionError('MCP terminated before response')
            response = json.loads(line)
            self.wire.append({'response': response})
            if response.get('id') == self.counter:
                return response

    def initialize(self):
        result = self.request('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
            'clientInfo': {'name': 'm02-installed-acceptance', 'version': '1'}})
        assert result['result']['serverInfo']['name'] == 'adapt-mcp', result
        self.process.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.process.stdin.flush()

    def call(self, name, arguments):
        return self.request('tools/call', {'name': name, 'arguments': arguments})['result']

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.reader.join(timeout=2)
        self.process.stdout.close()
        stderr = self.process.stderr.read()
        self.process.stderr.close()
        (self.directory / 'exchange.json').write_text(json.dumps(self.wire, ensure_ascii=False, indent=2), encoding='utf-8')
        (self.directory / 'stderr.txt').write_text(stderr, encoding='utf-8')
        assert self.process.returncode == 0, stderr
        assert not stderr, stderr


class PreparationChecks(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M022_EVIDENCE']) / (self.id().split('.')[-1] + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.workspace = self.base / 'authorized'
        self.workspace.mkdir()
        self.project = self.base / 'project'
        self.project.mkdir()
        self.document = self.project / 'requirements.txt'
        self.document.write_text('Operator input only; no extracted or accepted truth.\n', encoding='utf-8')
        self.target = self.workspace / 'ADAPT'
        self.params = dict(workspace=str(self.workspace), target=str(self.target), projectDirectory=str(self.project),
            document=str(self.document), projectName='Harbor Monitor', projectType='API Service',
            deploymentMode='MODE_B_REQUIREMENTS_ONLY', routingMode='PROTECTED_DEFAULT', date='2026-12-10', typeJustification='NONE')
        self.arguments = {key: value for key, value in self.params.items() if key not in scaffold.PATH_PARAMETERS}
        self.config = self.base / 'trusted.json'
        self.config.write_text(json.dumps({'schemaVersion': 2, 'scaffoldBinding': {
            key: self.params[key] for key in scaffold.PATH_PARAMETERS}}), encoding='utf-8')
        self.binding = load_launch(str(self.config))
        self.engine = scaffold.Scaffold()

    @contextmanager
    def session(self, config=None, command=None):
        client = Session(config or self.config, self.base / ('wire-' + uuid.uuid4().hex[:8]), command)
        try:
            client.initialize()
            yield client
        finally:
            client.close()

    def valid(self, result):
        self.assertFalse(result.get('isError', False), result)
        value = result['structuredContent']
        self.assertEqual(json.loads(result['content'][0]['text']), value)
        self.assertLessEqual(len(json.dumps(value).encode('utf-8')), preparation.MAX_RESULT_BYTES)
        return value

    def test_T01_T02_T07_schemas_and_actual_capabilities(self):
        with self.session() as client:
            tools = client.request('tools/list', {})['result']['tools']
            self.assertEqual([tool['name'] for tool in tools], TOOLS)
            for tool in tools:
                self.assertTrue(tool['annotations']['readOnlyHint'])
                self.assertFalse(tool['annotations']['destructiveHint'])
                self.assertFalse(tool['inputSchema']['additionalProperties'])
            caps = self.valid(client.call('adapt_capabilities', {}))
            self.assertEqual(caps['runtimeVersion'], __version__)
            self.assertEqual(caps['frameworkVersion'], 'ADAPT-FW-0011')
            self.assertEqual(caps['deploymentModes'], ['MODE_A_EXISTING_SOLUTION', 'MODE_B_REQUIREMENTS_ONLY'])
            self.assertEqual(caps['routingChoices'], ['PROTECTED_DEFAULT', 'DUAL_WRITE'])
            self.assertEqual(caps['initializationSchema'], scaffold.parameter_schema())
            self.assertEqual(caps['mcpInitializationSchema'], scaffold.parameter_schema(False))
            self.assertFalse(caps['mcpScaffoldMutationSupported'])
            self.assertEqual(caps['scaffoldCapabilities'], ['preview', 'create', 'validate'])
            self.assertEqual(caps['mcpScaffoldCapabilities'], ['preview'])
            jsonschema.validate(caps, tools[1]['outputSchema'])
            self.assertFalse(self.target.exists())

    def test_T03_T04_installed_MCP_CLI_preview_equivalence(self):
        params_file = self.base / 'parameters.json'
        params_file.write_text(json.dumps(self.params), encoding='utf-8')
        cli = subprocess.run([str(Path(sys.executable).with_name('adapt-scaffold.exe')), 'preview', '--parameters', str(params_file)],
            cwd=self.base, capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        expected = json.loads(cli.stdout)
        with self.session() as client:
            result = self.valid(client.call('adapt_scaffold_plan', self.arguments))
            for output, source in [('parameters', 'parameters'), ('frameworkVersion', 'frameworkVersion'),
                                   ('fileInventory', 'inventory'), ('directories', 'directories'), ('conflicts', 'conflicts'),
                                   ('previewIdentity', 'planSha256'), ('canProceed', 'canProceed')]:
                self.assertEqual(result[output], expected[source])
            self.assertEqual(result['workspaceIdentity']['path'], str(self.workspace))
            self.assertEqual(result['pendingResponsibilities'], scaffold.pending_responsibilities(self.arguments['deploymentMode']))
            self.assertNotIn('before', result)
            self.assertNotIn('inputs', result)
            tool = client.request('tools/list', {})['result']['tools'][2]
            jsonschema.validate(result, tool['outputSchema'])
            (self.base / 'example-plan.json').write_text(json.dumps(result, indent=2), encoding='utf-8')

    def test_T05_preview_identity_tracks_parameters_and_target_state(self):
        with self.session() as client:
            first = self.valid(client.call('adapt_scaffold_plan', self.arguments))
            changed = self.valid(client.call('adapt_scaffold_plan', {**self.arguments, 'projectName': 'Another identity'}))
            self.assertNotEqual(first['previewIdentity'], changed['previewIdentity'])
            (self.workspace / 'unrelated.txt').write_text('Changed by test operator')
            updated = self.valid(client.call('adapt_scaffold_plan', self.arguments))
            self.assertNotEqual(first['previewIdentity'], updated['previewIdentity'])

    def test_T06_unknown_missing_invalid_and_oversized_arguments(self):
        invalid = [{}, {**self.arguments, 'unknown': 'value'}, {**self.arguments, 'projectName': '{{NAME}}'},
                   {**self.arguments, 'routingMode': 'DEFAULT'}, {**self.arguments, 'date': '2026-02-30'},
                   {**self.arguments, 'projectName': 'x' * 1025}, {**self.arguments, 'projectName': 42},
                   {**self.arguments, 'projectName': '\u6f22' * 1024, 'projectType': '\u6f22' * 1024, 'typeJustification': '\u6f22' * 1024}]
        with self.session() as client:
            for args in invalid:
                with self.subTest(args=args):
                    result = client.call('adapt_scaffold_plan', args)
                    self.assertTrue(result['isError'])
                    self.assertLess(len(result['content'][0]['text'].encode('utf-8')), 1024)
            for name in ['adapt_state', 'adapt_capabilities', 'adapt_scaffold_create', 'read_file', 'shell']:
                result = client.call(name, {'path': 'SECRET'})
                self.assertTrue(result['isError'])
                self.assertNotIn('SECRET', json.dumps(result))
            missing = client.request('tools/call', {'name': 'adapt_capabilities'})
            self.assertTrue('error' in missing or missing['result'].get('isError'))

    def test_T07_all_mode_and_routing_preview_combinations(self):
        with self.session() as client:
            for mode in ['MODE_B_REQUIREMENTS_ONLY', 'MODE_A_EXISTING_SOLUTION']:
                if mode.startswith('MODE_A'):
                    (self.project / 'application.py').write_text('pass\n')
                for routing in ['PROTECTED_DEFAULT', 'DUAL_WRITE']:
                    result = self.valid(client.call('adapt_scaffold_plan', {**self.arguments, 'deploymentMode': mode, 'routingMode': routing}))
                    self.assertEqual(result['parameters']['deploymentMode'], mode)
                    self.assertEqual(result['parameters']['routingMode'], routing)

    def test_T08_nonempty_and_existing_instance_conflicts(self):
        self.target.mkdir()
        (self.target / 'unrelated.txt').write_text('Preserve this')
        before = scaffold.snapshot(self.workspace)
        with self.session() as client:
            result = self.valid(client.call('adapt_scaffold_plan', self.arguments))
            self.assertFalse(result['canProceed'])
            self.assertEqual(result['conflicts'], ['unrelated.txt'])
        self.assertEqual(before, scaffold.snapshot(self.workspace))
        other = self.workspace / 'Generated'
        params = {**self.params, 'target': str(other)}
        self.engine.create(self.engine.preview(params), params)
        self.config.write_text(json.dumps({'schemaVersion': 2, 'scaffoldBinding': {key: params[key] for key in scaffold.PATH_PARAMETERS}}), encoding='utf-8')
        before = scaffold.snapshot(self.workspace)
        with self.session() as client:
            self.assertFalse(self.valid(client.call('adapt_scaffold_plan', self.arguments))['canProceed'])
        self.assertEqual(before, scaffold.snapshot(self.workspace))

    def test_T09_client_cannot_supply_roots_and_binding_rejects_escape(self):
        with self.session() as client:
            for key in sorted(scaffold.PATH_PARAMETERS):
                result = client.call('adapt_scaffold_plan', {**self.arguments, key: str(self.base / 'SECRET')})
                self.assertTrue(result['isError'])
                self.assertNotIn('SECRET', json.dumps(result))
        for target in [str(self.base / 'outside'), str(self.workspace / '..' / 'outside')]:
            config = self.base / 'invalid.json'
            config.write_text(json.dumps({'schemaVersion': 2, 'scaffoldBinding': {
                key: target if key == 'target' else self.params[key] for key in scaffold.PATH_PARAMETERS}}), encoding='utf-8')
            with self.assertRaises(AccessError):
                load_launch(str(config))
        link = self.workspace / 'junction'
        created = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(self.project)], capture_output=True, text=True)
        self.assertEqual(created.returncode, 0, created.stderr)
        try:
            with self.assertRaises((ValueError, OSError)):
                preparation.scaffold_plan(self.binding, self.arguments)
        finally:
            link.rmdir()
        link.symlink_to(self.project, target_is_directory=True)
        try:
            with self.assertRaises((ValueError, OSError)):
                preparation.scaffold_plan(self.binding, self.arguments)
        finally:
            link.unlink()

    def test_T10_T11_repeated_preview_no_mutation_or_invented_state(self):
        before = scaffold.snapshot(self.workspace)
        project_before = scaffold.snapshot(self.project)
        with self.session() as client:
            previews = [self.valid(client.call('adapt_scaffold_plan', self.arguments)) for _ in range(3)]
            self.assertEqual(previews[0], previews[1])
            self.assertEqual(previews[0], previews[2])
            result = client.call('adapt_state', {})
            self.assertTrue(result['isError'])
            self.assertNotIn('structuredContent', result)
            self.assertNotIn('controlPlane', json.dumps(result))
        self.assertEqual(before, scaffold.snapshot(self.workspace))
        self.assertEqual(project_before, scaffold.snapshot(self.project))
        self.assertFalse(self.target.exists())

    def test_T12_legacy_launch_state_and_capabilities_are_compatible(self):
        self.engine.create(self.engine.preview(self.params), self.params)
        old = self.base / 'v1.json'
        old.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.target)}), encoding='utf-8')
        before = scaffold.snapshot(self.workspace)
        with self.session(old) as client:
            state = self.valid(client.call('adapt_state', {}))['controlPlane']
            self.assertEqual(state['ProjectName'], 'Harbor Monitor')
            self.assertEqual(len(state), 21)
            self.valid(client.call('adapt_capabilities', {}))
            error = client.call('adapt_scaffold_plan', self.arguments)
            self.assertTrue(error['isError'])
            self.assertIn('version 2', error['content'][0]['text'])
        self.assertEqual(before, scaffold.snapshot(self.workspace))

    def test_T13_bounds_before_parse_inventory_response_and_M01_limits(self):
        with self.assertRaises(AccessError):
            server.BoundedInput(io.BytesIO(b'x' * (preparation.MAX_WIRE_BYTES + 1))).readline()
        with self.assertRaises(AccessError):
            preparation.bounded({'oversized': 'x' * preparation.MAX_RESULT_BYTES})
        with patch.object(preparation, 'MAX_PLAN_FILES', 1), self.assertRaises(AccessError):
            preparation.scaffold_plan(self.binding, self.arguments)
        with patch.object(preparation, 'MAX_RESULT_BYTES', 1), self.assertRaises(AccessError):
            preparation.scaffold_plan(self.binding, self.arguments)
        with patch.object(scaffold, 'MAX_ENTRIES', 1), self.assertRaises(ValueError):
            preparation.scaffold_plan(self.binding, self.arguments)
        process = subprocess.run([sys.executable, '-B', '-I', '-m', 'adapt_mcp', '--config', str(self.config)],
            input=b' ' * (preparation.MAX_WIRE_BYTES + 1) + b'\n', cwd=self.base, capture_output=True, timeout=30)
        self.assertEqual(process.returncode, 2)
        self.assertLess(len(process.stderr), 4096)
        self.assertEqual(process.stdout, b'')
        self.assertEqual(server.MAX_PAYLOAD, 65536)

    def test_safe_writer_rejects_oversized_response_frame(self):
        import mcp_types as types
        from mcp.shared.message import SessionMessage
        class Writer:
            async def send(self, item):
                raise AssertionError('Oversized response must never reach the transport')
        message = SessionMessage(types.JSONRPCResponse(jsonrpc='2.0', id=1,
            result={'oversized': 'x' * preparation.MAX_WIRE_OUTPUT_BYTES}))
        coroutine = server.SafeWriter(Writer()).send(message)
        try:
            with self.assertRaises(AccessError):
                coroutine.send(None)
        finally:
            coroutine.close()

    def test_M02_1_cli_identity_unchanged(self):
        original_python = os.environ['ADAPT_M02_1_INSTALLED_PYTHON']
        params_file = self.base / 'parameters.json'
        params_file.write_text(json.dumps(self.params), encoding='utf-8')
        results = []
        for interpreter in [original_python, sys.executable]:
            result = subprocess.run([str(Path(interpreter).with_name('adapt-scaffold.exe')), 'preview', '--parameters', str(params_file)],
                cwd=self.base, capture_output=True, text=True, encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            results.append(json.loads(result.stdout))
        self.assertEqual(results[0], results[1])

    def test_binding_identity_changes_require_relaunch(self):
        self.workspace.rename(self.base / 'old-output')
        self.workspace.mkdir()
        with self.assertRaises(AccessError):
            preparation.scaffold_plan(self.binding, self.arguments)

    def test_T14_T16_installed_standard_user_observation(self):
        audit = self.base / 'runtime-observation.json'
        wrapper = r'''
import sys,json,os,ctypes
from ctypes import wintypes
sys.dont_write_bytecode=True
log=open(sys.argv[2],'x',encoding='utf-8')
events=[];checkout_reads=[]
def record(event,args):events.append([event,[str(value) for value in args]])
def audit(event,args):
 if event.startswith('socket.') or event in ['subprocess.Popen','os.system','os.chmod','os.chown','os.mkdir','os.remove','os.rename','os.rmdir','os.link','os.symlink']:
  record(event,args)
 if event=='ctypes.dlsym' and str(args[-1]) in ['CreateAppContainerProfile','DeleteAppContainerProfile','SetFileSecurityW','SetNamedSecurityInfoW','NetworkIsolationSetAppContainerConfig','ShellExecuteExW','RegSetValueExW']:
  record(event,args)
 if event=='open' and isinstance(args[0],str):
  name,mode,flags=args
  if name.replace('\\','/').casefold().startswith(sys.argv[3].replace('\\','/').casefold()+'/'):checkout_reads.append(name)
  if name.casefold() not in ['nul','/dev/null'] and (any(c in (mode or '') for c in 'wax+') or flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)):
   record('filesystem.write',args)
sys.addaudithook(audit)
import socket
original=socket.socket.listen
def listen(sock,*args,**kwargs):
 record('socket.listen',[sock.getsockname()])
 return original(sock,*args,**kwargs)
socket.socket.listen=listen
k=ctypes.WinDLL('kernel32',use_last_error=True);a=ctypes.WinDLL('advapi32',use_last_error=True)
k.GetCurrentProcess.restype=wintypes.HANDLE
a.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
a.GetTokenInformation.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
k.CloseHandle.argtypes=[wintypes.HANDLE]
token=wintypes.HANDLE();value=wintypes.DWORD();size=wintypes.DWORD()
assert a.OpenProcessToken(k.GetCurrentProcess(),8,ctypes.byref(token))
try:assert a.GetTokenInformation(token,20,ctypes.byref(value),ctypes.sizeof(value),ctypes.byref(size))
finally:k.CloseHandle(token)
from adapt_mcp import server,scaffold
try:raise SystemExit(server.main(['--config',sys.argv[1]]))
finally:
 log.write(json.dumps({'elevated':bool(value.value),'events':events,'checkoutReads':checkout_reads,
  'server':server.__file__,'scaffold':scaffold.__file__}));log.close()
'''
        checkout = Path(__file__).resolve().parents[3]
        command = [sys.executable, '-B', '-I', '-c', wrapper, str(self.config), str(audit), str(checkout)]
        before = scaffold.snapshot(self.workspace)
        project_before = scaffold.snapshot(self.project)
        with self.session(command=command) as client:
            self.valid(client.call('adapt_capabilities', {}))
            for _ in range(3):
                self.valid(client.call('adapt_scaffold_plan', self.arguments))
        observation = json.loads(audit.read_text('utf-8'))
        self.assertFalse(observation['elevated'])
        self.assertEqual(observation['events'], [])
        self.assertEqual(observation['checkoutReads'], [])
        self.assertIn('site-packages', observation['server'])
        self.assertIn('site-packages', observation['scaffold'])
        self.assertEqual(before, scaffold.snapshot(self.workspace))
        self.assertEqual(project_before, scaffold.snapshot(self.project))


if __name__ == '__main__':
    unittest.main(verbosity=2)
