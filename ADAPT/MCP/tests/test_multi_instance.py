"""Installed three-project isolation; canonical co-location remains prohibited."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import uuid

from adapt_mcp import scaffold, server
from adapt_mcp.access import AccessError
from adapt_mcp.launch import load_launch
from multi_instance_fixtures import projects, authorize, inventory, dump
from test_preparation import Session


class MultiInstanceChecks(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M024_EVIDENCE']) / (self.id().split('.')[-1] + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.profiles = projects(self.base)
        self.engine = scaffold.Scaffold()

    @contextmanager
    def session(self, config):
        session = Session(config, self.base / ('wire-' + uuid.uuid4().hex[:8]))
        try:
            session.initialize()
            yield session
        finally:
            session.close()

    def state(self, client):
        response = client.call('adapt_state', {})
        self.assertFalse(response.get('isError', False), response)
        return response['structuredContent']['controlPlane']

    def create(self, profile):
        plan = authorize(profile)
        with self.session(profile['authorized']) as client:
            result = client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']})
            self.assertFalse(result.get('isError', False), result)
            self.assertEqual(result['structuredContent']['status'], 'CREATED_VALIDATED')
        return plan

    def test_T01_T02_T03_T04_T06_T11_three_permitted_projects_one_installation(self):
        runtime = Path(server.__file__).read_bytes()
        resource_ids = []
        for label, profile in self.profiles.items():
            plan = self.create(profile)
            self.assertEqual(plan['frameworkVersion'], 'ADAPT-FW-0011')
            resource_ids.append(plan['templateIdentity'])
            self.assertEqual(inventory(profile['target']), plan['inventory'])
            self.assertEqual(self.engine.validate(profile['params'])['mechanicalValidation'], 'PASS')
            doctor = subprocess.run([sys.executable, '-B', str(profile['target'] / 'TOOLS/adapt.py'), 'doctor',
                '--instance', str(profile['target']), '--json'], capture_output=True, text=True, timeout=30)
            self.assertEqual(doctor.returncode, 0, doctor.stdout + doctor.stderr)
            self.assertEqual(inventory(profile['project']), profile['projectBefore'])
            self.assertEqual(inventory(profile['project'] / '.git'), profile['gitBefore'])
            self.assertEqual((profile['workspace'] / 'unrelated.txt').read_bytes(),
                             b'Unrelated existing workspace file; preserve exactly.\r\n')
            with self.session(profile['stateConfig']) as client:
                state = self.state(client)
                self.assertEqual(state['ProjectName'], profile['params']['projectName'])
                self.assertEqual(state['DeploymentMode'], profile['params']['deploymentMode'])
                self.assertEqual(state['RoutingMode'], profile['params']['routingMode'])
        self.assertEqual(len(set(resource_ids)), 1)
        self.assertEqual(Path(server.__file__).read_bytes(), runtime)

    def test_T08_cross_instance_authorization_and_paths_rejected(self):
        first, second = self.profiles['A'], self.profiles['B']
        authorize(first)
        authorize(second)
        mixed = self.base / 'cross-instance-config.json'
        source = json.loads(first['authorized'].read_text('utf-8'))
        dump(mixed, {**source, 'scaffoldBinding': second['paths']})
        with self.assertRaises(AccessError):
            load_launch(str(mixed))
        with self.session(second['authorized']) as client:
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': first['plan']['planSha256']})['isError'])
        self.assertFalse(first['target'].exists())
        self.assertFalse(second['target'].exists())

    def test_T10_repeated_readonly_cannot_expose_another_project(self):
        for profile in self.profiles.values():
            self.create(profile)
        before = {key: inventory(profile['directory']) for key, profile in self.profiles.items()}
        for label, profile in self.profiles.items():
            others = [value for key, value in self.profiles.items() if key != label]
            with self.session(profile['readonly']) as client:
                for _ in range(3):
                    state = self.state(client)
                    self.assertEqual(state['ProjectName'], profile['params']['projectName'])
                    self.assertTrue(all(state['ProjectName'] != other['params']['projectName'] for other in others))
                for other in others:
                    self.assertTrue(client.call('adapt_state', {'instanceRoot': str(other['target'])})['isError'])
                    arguments = {key: value for key, value in profile['params'].items() if key not in scaffold.PATH_PARAMETERS}
                    self.assertTrue(client.call('adapt_scaffold_plan', {**arguments, 'target': str(other['target'])})['isError'])
                tools = client.request('tools/list', {})['result']['tools']
                self.assertEqual([tool['name'] for tool in tools], ['adapt_state', 'adapt_capabilities', 'adapt_scaffold_plan'])
        self.assertEqual({key: inventory(profile['directory']) for key, profile in self.profiles.items()}, before)

    def test_retained_canonical_placement_and_git_metadata_restrictions(self):
        profile = self.profiles['A']
        for target, workspace in [(profile['project'] / 'ADAPT', profile['project']),
                                  (profile['project'] / '.git' / 'ADAPT', profile['project'] / '.git')]:
            params = {**profile['params'], 'workspace': str(workspace), 'target': str(target)}
            with self.subTest(target=str(target)), self.assertRaises((ValueError, OSError)):
                self.engine.preview(params)
            config = self.base / ('invalid-' + uuid.uuid4().hex + '.json')
            dump(config, {'schemaVersion': 2, 'scaffoldBinding': {key: params[key] for key in scaffold.PATH_PARAMETERS}})
            with self.assertRaises(AccessError):
                load_launch(str(config))
        self.assertEqual(inventory(profile['project']), profile['projectBefore'])

    def test_T07_existing_instance_never_overwritten_by_another_profile(self):
        profile = self.profiles['A']
        self.create(profile)
        before = inventory(profile['directory'])
        preview = self.engine.preview(profile['params'])
        self.assertFalse(preview['canProceed'])
        with self.assertRaises(AccessError):
            load_launch(str(profile['authorized']))
        self.assertEqual(inventory(profile['directory']), before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
