"""Installed M02.3 authorization, mutation and interruption acceptance."""
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import unittest
import uuid
from unittest.mock import patch

import jsonschema
import test_preparation as fixtures
from adapt_mcp import scaffold, server
from adapt_mcp.access import AccessError
from adapt_mcp.launch import load_launch


class CreationChecks(unittest.TestCase):
    setUp = fixtures.PreparationChecks.setUp
    session = fixtures.PreparationChecks.session
    valid = fixtures.PreparationChecks.valid

    def enable(self, cli=False):
        attempt = uuid.uuid4().hex[:8]
        self.parameters_file = self.base / ('operator-parameters-' + attempt + '.json')
        self.parameters_file.write_text(json.dumps(self.params), encoding='utf-8')
        if cli:
            result = self.cli('preview', self.parameters_file)
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
        else:
            plan = self.engine.preview(self.params)
        self.preview_file = self.base / ('operator-full-preview-' + attempt + '.json')
        self.preview_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
        shutil.copyfile(self.preview_file, self.base / ('reviewed-plan-evidence-' + attempt + '.json'))
        self.authorization = {'operation': 'SCAFFOLD_CREATE', 'previewFile': str(self.preview_file), 'previewIdentity': plan['planSha256']}
        self.enabled_config = self.base / ('operator-enabled-' + attempt + '.json')
        self.enabled_config.write_text(json.dumps({'schemaVersion': 3,
            'scaffoldBinding': {key: self.params[key] for key in scaffold.PATH_PARAMETERS},
            'creationAuthorization': self.authorization}), encoding='utf-8')
        self.enabled_binding = load_launch(str(self.enabled_config))
        self.plan = plan
        return plan

    def cli(self, command, parameters, preview=None):
        args = [str(Path(sys.executable).with_name('adapt-scaffold.exe')), command, '--parameters', str(parameters)]
        if preview is not None:
            args += ['--preview', str(preview)]
        return subprocess.run(args, cwd=self.base, capture_output=True, text=True, encoding='utf-8', timeout=60)

    def invoke(self, binding=None, arguments=None):
        return server.dispatch_tool(binding or self.enabled_binding, {'name': 'adapt_scaffold_create',
            'arguments': arguments if arguments is not None else {'previewIdentity': self.plan['planSha256']}})

    def test_T01_T02_readonly_v1_v2_never_expose_creation(self):
        before = scaffold.snapshot(self.workspace)
        with self.session() as client:
            tools = client.request('tools/list', {})['result']['tools']
            self.assertEqual([tool['name'] for tool in tools], fixtures.TOOLS)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': '0' * 64})['isError'])
            self.assertFalse(self.valid(client.call('adapt_capabilities', {}))['mcpScaffoldMutationSupported'])
        self.assertEqual(before, scaffold.snapshot(self.workspace))
        self.engine.create(self.engine.preview(self.params), self.params)
        old = self.base / 'v1.json'
        old.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.target)}), encoding='utf-8')
        with self.session(old) as client:
            self.assertEqual([tool['name'] for tool in client.request('tools/list', {})['result']['tools']], fixtures.TOOLS)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': '0' * 64})['isError'])
            self.assertEqual(self.valid(client.call('adapt_state', {}))['controlPlane']['ProjectName'], self.params['projectName'])

    def test_T03_T04_T12_T13_installed_authorized_creation_and_state_relaunch(self):
        unrelated = self.workspace / 'application.txt'
        unrelated.write_text('Unrelated application metadata must survive.\n')
        project_before = scaffold.snapshot(self.project)
        before = scaffold.snapshot(self.workspace)
        plan = self.enable(cli=True)
        with self.session(self.enabled_config) as client:
            tools = client.request('tools/list', {})['result']['tools']
            self.assertEqual([tool['name'] for tool in tools], fixtures.TOOLS + ['adapt_scaffold_create'])
            tool = tools[-1]
            self.assertFalse(tool['annotations']['readOnlyHint'])
            self.assertFalse(tool['annotations']['destructiveHint'])
            self.assertFalse(tool['annotations']['idempotentHint'])
            self.assertEqual(tool['inputSchema']['required'], ['previewIdentity'])
            self.assertFalse(tool['inputSchema']['additionalProperties'])
            caps = self.valid(client.call('adapt_capabilities', {}))
            self.assertTrue(caps['mcpScaffoldMutationSupported'])
            self.assertEqual(caps['mcpScaffoldCapabilities'], ['preview', 'create'])
            self.assertEqual(caps['creationAuthorization']['previewIdentity'], plan['planSha256'])
            self.assertEqual(caps['creationAuthorization']['parameters'], plan['parameters'])
            self.assertFalse(caps['creationAuthorization']['durableReplayProtection'])
            self.assertEqual(caps['creationAuthorization']['attemptState'], 'READY')
            self.assertTrue(caps['creationAuthorization']['attemptAvailable'])
            result = self.valid(client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']}))
            jsonschema.validate(result, tool['outputSchema'])
            self.assertEqual(result['status'], 'CREATED_VALIDATED')
            self.assertEqual(result['validation']['files'], 134)
            self.assertTrue(result['relaunchForState'])
            self.assertTrue(client.call('adapt_state', {})['isError'])
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']})['isError'])
            consumed = self.valid(client.call('adapt_capabilities', {}))['creationAuthorization']
            self.assertEqual(consumed['attemptState'], 'SUCCEEDED')
            self.assertFalse(consumed['attemptAvailable'])
        self.assertEqual(project_before, scaffold.snapshot(self.project))
        self.assertEqual(before, scaffold.snapshot(self.workspace, omit=self.target))
        self.assertFalse((self.target / scaffold.OWNER).exists())
        self.assertEqual(self.cli('validate', self.parameters_file).returncode, 0)
        old = self.base / 'relaunch-readonly.json'
        old.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.target)}), encoding='utf-8')
        with self.session(old) as client:
            state = self.valid(client.call('adapt_state', {}))['controlPlane']
            self.assertEqual(len(state), 21)
            self.assertEqual(state['ProjectName'], self.params['projectName'])
            self.assertEqual(state['SourceTruthVersion'], 'NONE')
            self.assertEqual(state['ExecutionReadiness'], 'NEEDS_PLANNING')

    def test_T05_MCP_and_CLI_equivalent_inventory(self):
        plan = self.enable()
        with self.session(self.enabled_config) as client:
            self.valid(client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']}))
        from test_scaffold import contents
        self.assertEqual(contents(self.target), plan['inventory'])
        second = self.workspace / 'Second'
        params = {**self.params, 'target': str(second)}
        parameter_file = self.base / 'second-parameters.json'
        parameter_file.write_text(json.dumps(params), encoding='utf-8')
        preview = self.cli('preview', parameter_file)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        preview_file = self.base / 'second-preview.json'
        preview_file.write_text(preview.stdout, encoding='utf-8')
        result = self.cli('create', parameter_file, preview_file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.cli('validate', parameter_file).returncode, 0)
        self.assertEqual({k: v for k, v in contents(self.target).items() if k != scaffold.REPORT},
                         {k: v for k, v in contents(second).items() if k != scaffold.REPORT})

    def test_T06_mismatched_hash_consumes_launch_and_cannot_retry(self):
        self.enable()
        with self.session(self.enabled_config) as client:
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': '0' * 64})['isError'])
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
            self.assertEqual(self.valid(client.call('adapt_capabilities', {}))['creationAuthorization']['attemptState'], 'FAILED')
        self.assertFalse(self.target.exists())

    def test_T06_modified_or_projection_preview_cannot_enable_creation(self):
        self.enable()
        for value in [{**self.plan, 'planSha256': '0' * 64},
                      {**self.plan, 'parameters': {**self.plan['parameters'], 'projectName': 'Changed'}},
                      {'parameters': self.plan['parameters'], 'previewIdentity': self.plan['planSha256'], 'canProceed': True}]:
            self.preview_file.write_text(json.dumps(value), encoding='utf-8')
            with self.assertRaises(AccessError):
                load_launch(str(self.enabled_config))
        self.assertFalse(self.target.exists())

    def test_T07_changed_document_and_before_state(self):
        self.enable()
        with self.session(self.enabled_config) as client:
            self.document.write_text('Changed after operator review')
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
        self.assertFalse(self.target.exists())
        self.enable()
        with self.session(self.enabled_config) as client:
            (self.workspace / 'changed.txt').write_text('Changed outside MCP after review')
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
        self.assertFalse(self.target.exists())

    def test_T07_changed_empty_target_identity(self):
        self.target.mkdir()
        self.enable()
        with self.session(self.enabled_config) as client:
            self.target.rename(self.base / 'prior-empty-target')
            self.target.mkdir()
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
        self.assertEqual(list(self.target.iterdir()), [])

    def test_T07_changed_authorization_parameters_or_artifact(self):
        self.enable()
        with self.session(self.enabled_config) as client:
            changed = {**self.plan, 'parameters': {**self.plan['parameters'], 'routingMode': 'DUAL_WRITE'}}
            self.preview_file.write_text(json.dumps(changed), encoding='utf-8')
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
        self.assertFalse(self.target.exists())

    def test_T07_changed_templates_and_identity_fail_before_mutation(self):
        resources = self.base / 'private-resource-copy'
        shutil.copytree(self.engine.resources, resources)
        engine = scaffold.Scaffold(resources)
        self.enable()
        original_class = scaffold.Scaffold
        with patch.object(scaffold, 'Scaffold', side_effect=lambda: engine):
            bound = load_launch(str(self.enabled_config))
            target = resources / 'CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
            target.write_bytes(target.read_bytes() + b'\n')
            manifest = resources / 'RESOURCE_MANIFEST.json'
            catalog = json.loads(manifest.read_text('utf-8'))
            catalog['files']['CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'] = scaffold.sha(target.read_bytes())
            manifest.write_text(json.dumps(catalog), encoding='utf-8')
            with self.assertRaises((ValueError, OSError)):
                self.invoke(binding=bound)
        self.assertIs(scaffold.Scaffold, original_class)
        self.assertFalse(self.target.exists())

    def test_T08_no_client_authority_paths_or_replacement_parameters(self):
        self.enable()
        for extras in [{'approved': True}, {'workspace': str(self.base)}, {'target': str(self.base / 'Outside')},
                       {'parameters': self.params}, {'operation': 'SCAFFOLD_CREATE'}, {'projectName': 'Replacement'}]:
            binding = load_launch(str(self.enabled_config))
            with self.subTest(extras=extras), self.assertRaises(AccessError):
                self.invoke(binding, {'previewIdentity': self.plan['planSha256'], **extras})
            self.assertEqual(binding.creation.info()['attemptState'], 'FAILED')
        self.assertFalse(self.target.exists())

    def test_T09_existing_instance_and_nonempty_target_preserved(self):
        self.enable()
        with self.session(self.enabled_config) as client:
            self.target.mkdir()
            (self.target / 'preserve.txt').write_text('Do not overwrite')
            before = scaffold.snapshot(self.workspace)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
            self.assertEqual(before, scaffold.snapshot(self.workspace))
        with self.assertRaises(AccessError):
            load_launch(str(self.enabled_config))

    def test_T09_instance_created_after_review_is_never_overwritten(self):
        self.enable(cli=True)
        with self.session(self.enabled_config) as client:
            created = self.cli('create', self.parameters_file, self.preview_file)
            self.assertEqual(created.returncode, 0, created.stderr)
            before = scaffold.snapshot(self.workspace)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
            self.assertEqual(before, scaffold.snapshot(self.workspace))

    def test_T10_actual_competing_requests_have_one_success(self):
        self.enable()
        with self.session(self.enabled_config) as client:
            for identifier in [100, 101]:
                request = {'jsonrpc': '2.0', 'id': identifier, 'method': 'tools/call', 'params': {
                    'name': 'adapt_scaffold_create', 'arguments': {'previewIdentity': self.plan['planSha256']}}}
                client.wire.append({'request': request})
                client.process.stdin.write(json.dumps(request) + '\n')
            client.process.stdin.flush()
            responses = {}
            while len(responses) < 2:
                line = client.lines.get(timeout=60)
                self.assertIsNotNone(line)
                response = json.loads(line)
                client.wire.append({'response': response})
                if response.get('id') in {100, 101}:
                    responses[response['id']] = response['result']
            self.assertEqual(sum(not value.get('isError', False) for value in responses.values()), 1)
            self.assertEqual(sum(value.get('isError', False) for value in responses.values()), 1)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
        self.assertEqual(self.engine.validate(self.params)['mechanicalValidation'], 'PASS')

    def test_T10_nonblocking_lock_rejects_a_real_thread_overlap(self):
        self.enable()
        entered, release = threading.Event(), threading.Event()
        original = scaffold.Scaffold.create
        errors = []
        def delayed(engine, *args):
            entered.set()
            if not release.wait(timeout=10):
                raise RuntimeError('Test watchdog expired')
            return original(engine, *args)
        def first():
            try:
                self.invoke()
            except BaseException as error:
                errors.append(error)
        with patch.object(scaffold.Scaffold, 'create', delayed):
            thread = threading.Thread(target=first)
            thread.start()
            try:
                self.assertTrue(entered.wait(timeout=10))
                with self.assertRaisesRegex(AccessError, 'already running'):
                    self.invoke()
            finally:
                release.set()
                thread.join(timeout=40)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(self.enabled_binding.creation.info()['attemptState'], 'SUCCEEDED')

    def test_T11_interruption_retains_OWNER_and_never_reports_success(self):
        self.enable()
        wrapper = r'''
import sys
from adapt_mcp import scaffold,server
original=scaffold.Scaffold.validate
def interrupted(self,*args,**kwargs):
 if kwargs.get('creating'):raise RuntimeError('Injected interruption after writing, before final validation')
 return original(self,*args,**kwargs)
scaffold.Scaffold.validate=interrupted
raise SystemExit(server.main(['--config',sys.argv[1]]))
'''
        command = [sys.executable, '-B', '-I', '-c', wrapper, str(self.enabled_config)]
        with self.session(self.enabled_config, command) as client:
            failed = client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})
            self.assertTrue(failed['isError'])
            self.assertNotIn('structuredContent', failed)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']})['isError'])
            self.assertEqual(self.valid(client.call('adapt_capabilities', {}))['creationAuthorization']['attemptState'], 'FAILED')
        self.assertTrue((self.target / scaffold.OWNER).is_file())
        with self.assertRaises(ValueError):
            self.engine.validate(self.params)
        with self.session(self.config) as client:
            self.assertTrue(client.call('adapt_state', {})['isError'])
        with self.assertRaises(AccessError):
            load_launch(str(self.enabled_config))

    def test_T16_installed_standard_user_mutation_is_target_only(self):
        self.enable()
        audit_file = self.base / 'mutation-observation.json'
        wrapper = r'''
import sys,json,os,ctypes
from ctypes import wintypes
sys.dont_write_bytecode=True
log=open(sys.argv[2],'x',encoding='utf-8')
events=[];writes=[];checkout_reads=[]
def record(event,args):events.append([event,[str(value) for value in args]])
def audit(event,args):
 if event.startswith('socket.') or event in ['subprocess.Popen','os.system','os.chmod','os.chown']:
  record(event,args)
 if event=='ctypes.dlsym' and str(args[-1]) in ['CreateAppContainerProfile','DeleteAppContainerProfile','SetFileSecurityW','SetNamedSecurityInfoW','NetworkIsolationSetAppContainerConfig','ShellExecuteExW','RegSetValueExW']:
  record(event,args)
 if event in ['os.mkdir','os.remove','os.rmdir','os.rename','os.link','os.symlink']:
  writes.append({'event':event,'path':str(args[0])})
  if event in ['os.rename','os.link','os.symlink']:writes.append({'event':event,'path':str(args[1])})
 if event=='open' and isinstance(args[0],str):
  name,mode,flags=args
  if name.replace('\\','/').casefold().startswith(sys.argv[3].replace('\\','/').casefold()+'/'):checkout_reads.append(name)
  if name.casefold() not in ['nul','/dev/null'] and (any(c in (mode or '') for c in 'wax+') or flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)):
   writes.append({'event':'filesystem.write','path':name})
sys.addaudithook(audit)
import socket
original=socket.socket.listen
def listen(sock,*args,**kwargs):
 record('socket.listen',[sock.getsockname()]);return original(sock,*args,**kwargs)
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
from adapt_mcp import server,creation
try:raise SystemExit(server.main(['--config',sys.argv[1]]))
finally:
 log.write(json.dumps({'elevated':bool(value.value),'events':events,'writes':writes,'checkoutReads':checkout_reads,
  'server':server.__file__,'creation':creation.__file__}));log.close()
'''
        checkout = Path(__file__).resolve().parents[3]
        command = [sys.executable, '-B', '-I', '-c', wrapper, str(self.enabled_config), str(audit_file), str(checkout)]
        project_before = scaffold.snapshot(self.project)
        with self.session(self.enabled_config, command) as client:
            self.valid(client.call('adapt_capabilities', {}))
            self.valid(client.call('adapt_scaffold_create', {'previewIdentity': self.plan['planSha256']}))
        observation = json.loads(audit_file.read_text('utf-8'))
        self.assertFalse(observation['elevated'])
        self.assertEqual(observation['events'], [])
        self.assertEqual(observation['checkoutReads'], [])
        self.assertGreaterEqual(len(observation['writes']), 134)
        self.assertTrue(all(Path(item['path']).is_relative_to(self.target) for item in observation['writes']), observation['writes'])
        self.assertIn('site-packages', observation['creation'])
        self.assertEqual(project_before, scaffold.snapshot(self.project))
        self.assertEqual(self.engine.validate(self.params)['mechanicalValidation'], 'PASS')


if __name__ == '__main__':
    unittest.main(verbosity=2)
