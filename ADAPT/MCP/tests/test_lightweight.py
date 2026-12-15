"""FW-0012 candidate-only acceptance; inventories derive from the issued contract."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import uuid

from adapt_mcp import scaffold, server
from adapt_mcp.shared_instance import OMISSIONS, instance_selection, read_contract
from adapt_mcp.framework_v12_identity import FW0012_VERSION, FW0012_MANIFEST_SHA256
from adapt_mcp.framework_binding import FrameworkBinding, FRAMEWORK_USE
from adapt_mcp.framework_resources import FrameworkResources
from adapt_mcp.launch import load_launch
from test_scaffold import InstalledScaffoldTests, CONTRACT, contents
from test_runtime import EXPECTED_FIELDS
from test_preparation import Session


def candidate_engine(mode):
    return scaffold.Scaffold(framework_version=FW0012_VERSION, resource_resolution=mode, framework_use=FRAMEWORK_USE)


def expected_files(mode):
    files = set(json.loads(CONTRACT.read_text())['files']) | {
        'TOOLS/governed_write.py', 'TOOLS/supporting_modules/operation_guard.py',
        'TOOLS/supporting_modules/guarded_operations.py', 'TOOLS/supporting_modules/source_promotion.py',
        'TOOLS/supporting_modules/intake_transition.py', 'STARTUP.md', '.adapt-framework.json'}
    return files - (set(OMISSIONS) if mode == 'SHARED_RUNTIME' else set())


def expected_initial_state(params):
    return dict(zip(EXPECTED_FIELDS, (params['projectName'], params['projectType'], params['deploymentMode'], params['routingMode'],
        'FULL_EXTERNAL_ADAPT_INSTANCE_SCAFFOLD', 'NONE', 'NONE', 'NONE', 'NONE', 'Director Lane',
        'NEEDS_PLANNING', 'INITIALIZED', 'NONE', 'NO', 'NONE', 'GAP-T11-001',
        'Mechanical scaffold ' + params['date'] + '; semantic initialization pending; STARTUP.md', 'NONE',
        'Run Director intake', 'NEVER', 'Mechanical scaffold only; extraction/discovery review pending. Type justification: ' + params['typeJustification'])))


class LightweightTests(unittest.TestCase):
    def setUp(self):
        helper = InstalledScaffoldTests()
        helper.setUp()
        self.base, self.workspace, self.project = helper.base, helper.workspace, helper.project
        self.params = {**helper.parameters, 'date': '2026-12-15'}
        self.engine = candidate_engine('SHARED_RUNTIME')

    def config(self, root, selection):
        path = self.base / ('trusted-' + uuid.uuid4().hex[:8] + '.json')
        path.write_text(json.dumps({'schemaVersion': 4, 'instanceRoot': str(root), 'frameworkBinding': selection}))
        return path

    def create(self, mode, name):
        params = {**self.params, 'target': str(self.workspace / name)}
        engine = candidate_engine(mode)
        plan = engine.preview(params)
        self.assertEqual(set(plan['inventory']), expected_files(mode))
        self.assertEqual(engine.create(plan, params)['mechanicalValidation'], 'PASS')
        self.assertEqual(engine.validate(params)['frameworkVersion'], FW0012_VERSION)
        self.assertEqual(set(contents(Path(params['target']))), expected_files(mode))
        return engine, params, plan

    def test_T01_T02_distinct_catalogs_and_approved_omissions(self):
        issued = FrameworkResources('ADAPT-FW-0011')
        candidate = FrameworkResources(FW0012_VERSION)
        self.assertEqual(len(issued.inventory()), 140)
        self.assertEqual(len(candidate.inventory()), 141)
        self.assertNotEqual(candidate.manifest_sha256, issued.manifest_sha256)
        contract = candidate.resolve('RESOURCE_RESOLUTION_CONTRACT.md').decode()
        for reference in OMISSIONS:
            self.assertIn(reference, contract)
        self.assertIn('FW-0012 release contract', contract)
        self.assertEqual(issued.resolve('TOOLS/supporting_modules/state_reader.py'), candidate.resolve('TOOLS/supporting_modules/state_reader.py'))

    def test_T03_issued_preview_equivalence_to_completed_M03_3(self):
        parameters = self.base / 'issued-parameters.json'; parameters.write_text(json.dumps(self.params))
        baseline = Path(os.environ['ADAPT_M034_BASELINE_PYTHON'])
        result = subprocess.run([str(baseline), '-B', '-I', '-c',
            "import json,sys;from pathlib import Path;from adapt_mcp.scaffold import Scaffold;print(json.dumps(Scaffold().preview(json.loads(Path(sys.argv[1]).read_text()))))",
            str(parameters)], cwd=self.base, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), scaffold.Scaffold().preview(self.params))

    def test_T04_T05_T06_T07_T08_two_candidate_arrangements(self):
        states = []
        for mode in ('STANDALONE', 'SHARED_RUNTIME'):
            engine, params, plan = self.create(mode, mode)
            root = Path(params['target'])
            self.assertEqual(instance_selection(root), engine.selection)
            for name in OMISSIONS:
                self.assertEqual((root / name).exists(), mode == 'STANDALONE')
            binding = load_launch(str(self.config(root, engine.selection)))
            state = server.dispatch_tool(binding, {'name': 'adapt_state', 'arguments': {}})
            self.assertEqual(state, {'controlPlane': expected_initial_state(params)})
            states.append(state)
            result = subprocess.run([sys.executable, '-B', str(root / 'TOOLS/adapt.py'), 'doctor', '--instance', str(root), '--json'],
                                    capture_output=True, text=True, timeout=60)
            (self.base / (mode + '-doctor.stdout')).write_text(result.stdout)
            (self.base / (mode + '-doctor.stderr')).write_text(result.stderr)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(states[0], states[1])

    def test_T08_local_governing_reader_uses_runtime_without_new_write_scope(self):
        engine, params, _ = self.create('SHARED_RUNTIME', 'Governing')
        root = Path(params['target']); before = contents(root)
        expected = FrameworkResources(FW0012_VERSION).resolve('CANONICAL_STARTERS/' + OMISSIONS[0])
        self.assertEqual(read_contract(root, OMISSIONS[0]), expected)
        program = "import sys;from pathlib import Path;sys.path.insert(0,str(Path(sys.argv[1])/'TOOLS'));from supporting_modules import guarded_operations as g;assert g.read(Path(sys.argv[1]),sys.argv[2]);assert not g._allowed(sys.argv[2],'SOURCE_PROMOTION');print('READ_ONLY_CONTRACT_RESOLVED')"
        result = subprocess.run([sys.executable, '-B', '-I', '-c', program, str(root), OMISSIONS[0]], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('READ_ONLY_CONTRACT_RESOLVED', result.stdout)
        self.assertEqual(contents(root), before)

    def test_T10_T11_T14_corrupt_or_incompatible_instance_binding_fails_closed(self):
        engine, params, _ = self.create('SHARED_RUNTIME', 'Binding')
        root = Path(params['target']); file = root / '.adapt-framework.json'; original = file.read_bytes()
        for key, value in [('frameworkVersion', 'ADAPT-FW-0011'), ('resourceManifestSha256', '0'*64),
                           ('frameworkUse', 'PRODUCTION'), ('resolutionMode', 'STANDALONE'), ('runtimeCapabilities', [])]:
            record = json.loads(original); record[key] = value; file.write_text(json.dumps(record))
            before = contents(root)
            with self.assertRaises(ValueError):
                read_contract(root, OMISSIONS[0])
            self.assertEqual(contents(root), before)
        file.write_bytes(b'{')
        with self.assertRaises(ValueError):
            read_contract(root, OMISSIONS[0])
        file.write_bytes(original)
        with self.assertRaises(ValueError):
            scaffold.Scaffold(framework_version=FW0012_VERSION)

    def test_T12_T13_authority_and_cross_arrangement_authorization(self):
        original = contents(self.project)
        standalone = candidate_engine('STANDALONE')
        plan = standalone.preview(self.params)
        with self.assertRaises(ValueError):
            self.engine.create(plan, self.params)
        with self.assertRaises(ValueError):
            scaffold.Scaffold().create(plan, self.params)
        self.assertEqual(contents(self.project), original)
        self.assertFalse(Path(self.params['target']).exists())

    def test_T13_actual_MCP_preview_authorized_creation_and_replay(self):
        plan = self.engine.preview(self.params)
        preview = self.base / 'preview.json'; preview.write_text(json.dumps(plan))
        config = self.base / 'create.json'
        config.write_text(json.dumps({'schemaVersion': 3,
            'scaffoldBinding': {key: self.params[key] for key in scaffold.PATH_PARAMETERS},
            'frameworkSelection': self.engine.selection,
            'creationAuthorization': {'operation': 'SCAFFOLD_CREATE', 'previewFile': str(preview), 'previewIdentity': plan['planSha256']}}))
        client = Session(config, self.base / 'wire')
        try:
            client.initialize()
            arguments = {key: value for key, value in self.params.items() if key not in scaffold.PATH_PARAMETERS}
            projected = client.call('adapt_scaffold_plan', arguments)
            self.assertFalse(projected.get('isError', False), projected)
            self.assertEqual(projected['structuredContent']['previewIdentity'], plan['planSha256'])
            created = client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']})
            self.assertFalse(created.get('isError', False), created)
            self.assertEqual(created['structuredContent']['frameworkVersion'], FW0012_VERSION)
            self.assertTrue(client.call('adapt_scaffold_create', {'previewIdentity': plan['planSha256']}).get('isError'))
        finally:
            client.close()

    def test_T14_standalone_independence_and_missing_runtime(self):
        python = Path(os.environ['ADAPT_M034_NO_RUNTIME_PYTHON'])
        for mode in ('STANDALONE', 'SHARED_RUNTIME'):
            engine, params, _ = self.create(mode, 'NoRuntime' + mode)
            root = Path(params['target']); before = contents(root)
            result = subprocess.run([str(python), '-B', str(root / 'TOOLS/adapt.py'), 'doctor', '--instance', str(root), '--json'],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode == 0, mode == 'STANDALONE', result.stdout + result.stderr)
            self.assertEqual(contents(root), before)


if __name__ == '__main__':
    unittest.main()
