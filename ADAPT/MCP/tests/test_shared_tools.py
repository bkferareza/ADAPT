"""Installed M03.2; literal states and published FW-0011 sources are independent oracles."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import uuid
from unittest.mock import patch

from adapt_mcp import access, framework_resources, server, shared_tools
from test_runtime import EXPECTED_FIELDS, document, values, inventory


class SharedToolTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M032_EVIDENCE']) / (self._testMethodName + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.root = self.base / 'instance'
        self.cp = self.root / '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
        self.cp.parent.mkdir(parents=True)
        self.expected = values()
        self.cp.write_text(document(self.expected), encoding='utf-8')
        self.config = self.base / 'trusted.json'
        self.config.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.root)}))
        self.binding = access.load_root(str(self.config))
        self.oracle_root = Path(os.environ['ADAPT_M032_ORACLE'])
        spec = importlib.util.spec_from_file_location('fw0011_original_reader', self.oracle_root / 'state_reader.py')
        self.original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.original)

    def provider(self):
        return shared_tools.SharedTools('ADAPT-FW-0011', self.binding)

    def put(self, reference, data):
        path = self.root / reference
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_T01_verified_implementations_contracts_and_explicit_version(self):
        provider = self.provider()
        self.assertEqual(provider.reader.FIELDS, EXPECTED_FIELDS)
        for name in shared_tools.TOOL_IDS:
            self.assertEqual(provider.resources.resolve(name), (self.oracle_root / Path(name).name).read_bytes())
        for name in shared_tools.CONTRACT_IDS:
            self.assertTrue(provider.resources.resolve(name))
        self.assertEqual(Path(provider.reader.__file__).parent, Path(shared_tools.__file__).parent)

    def test_T02_T03_literal_and_original_parity(self):
        for kind in ('idle', 'blocked', 'unicode'):
            expected = values(kind)
            self.cp.write_text(document(expected), encoding='utf-8')
            before = inventory(self.root)
            self.assertEqual(self.original.read_state(self.root), expected)
            self.assertEqual(server.get_state(self.binding), {'controlPlane': expected})
            self.assertEqual(tuple(server.get_state(self.binding)['controlPlane']), EXPECTED_FIELDS)
            self.assertEqual(inventory(self.root), before)
        original = document(self.expected)
        malformed = [original.replace('| ProjectName |', '| UnknownField |'),
                     original.replace('| Notes |', '| ProjectName |'),
                     original.replace('## Control Plane State', '## Wrong State'),
                     original.replace('| ProjectName | Fixture |\n', '')]
        for text in malformed:
            self.cp.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError):
                self.original.read_state(self.root)
            with self.assertRaises(access.AccessError):
                server.get_state(self.binding)

    def test_T04_owner_head_and_conflicting_ownership_parity(self):
        owner = {'schemaVersion': 1, 'operationId': 'SYNTHETIC-M032', 'manifestSha256': 'a'*64, 'kind': 'SOURCE_PROMOTION'}
        head = {'schemaVersion': 1, 'operationId': 'SYNTHETIC-OTHER', 'manifestSha256': 'c'*64,
                'commitSha256': 'b'*64, 'sequence': 2}
        self.put('.adapt-operations/HEAD.json', json.dumps(head).encode())
        self.assertEqual(self.original.read_state(self.root), self.expected)
        self.assertEqual(server.get_state(self.binding), {'controlPlane': self.expected})
        self.put('.adapt-operations/OWNER.json', json.dumps(owner).encode())
        before = inventory(self.root)
        with self.assertRaises(ValueError):
            self.original.read_state(self.root)
        with self.assertRaises(access.AccessError):
            server.get_state(self.binding)
        self.assertEqual(inventory(self.root), before)

    def test_T05_T06_executable_free_and_unrelated_poison_never_loaded(self):
        self.assertFalse((self.root / 'TOOLS').exists())
        marker = self.base / 'EXECUTED'
        self.put('untrusted.py', ('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("BAD")\n').encode())
        self.assertEqual(server.get_state(self.binding), {'controlPlane': self.expected})
        self.assertFalse(marker.exists())
        self.assertFalse((self.root / 'TOOLS').exists())

    def test_T06_T07_local_poison_and_custom_contract_fail_closed_without_execution(self):
        resources = framework_resources.FrameworkResources('ADAPT-FW-0011')
        for name in shared_tools.LOCAL_IDS:
            path = self.put(name.removeprefix('CANONICAL_STARTERS/'), resources.resolve(name))
            self.assertEqual(server.get_state(self.binding), {'controlPlane': self.expected})
            marker = self.base / 'EXECUTED'
            path.write_bytes(('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("BAD")\n').encode())
            before = inventory(self.root)
            with self.assertRaises(access.AccessError):
                server.get_state(self.binding)
            self.assertFalse(marker.exists())
            self.assertEqual(inventory(self.root), before)
            path.write_bytes(resources.resolve(name))

    def test_T07_unsupported_versions_and_corrupted_installed_implementation(self):
        for version in (None, '', 'latest', 'ADAPT-FW-0010', 'ADAPT-FW-0012'):
            with self.assertRaises(ValueError):
                shared_tools.SharedTools(version, self.binding)
            with self.assertRaises(access.AccessError):
                server.get_state(self.binding, framework_version=version)
        original = shared_tools.read_exact
        for name in ('state_reader.py', 'operation_guard.py'):
            with patch.object(shared_tools, 'read_exact', side_effect=lambda path, *a, **k:
                 b'corrupt implementation' if path.name == name and path.parent == Path(shared_tools.__file__).parent
                 else original(path, *a, **k)):
                with self.assertRaisesRegex(access.AccessError, 'identity mismatch'):
                    shared_tools.verified_reader('ADAPT-FW-0011')

    def test_T07_corrupted_pinned_resource_rejected(self):
        copy = self.base / 'resources'
        shutil.copytree(Path(shared_tools.__file__).with_name('scaffold_data'), copy)
        (copy / shared_tools.CONTRACT_IDS[0]).write_bytes(b'corrupt schema')
        original = framework_resources.FrameworkResources
        with patch.object(shared_tools, 'FrameworkResources', side_effect=lambda version: original(version, _resource_root=copy)):
            with self.assertRaises(ValueError):
                self.provider()

    def test_T07_contract_windows_newlines_preserve_standalone_semantics(self):
        resources = framework_resources.FrameworkResources('ADAPT-FW-0011')
        for reference in shared_tools.CONTRACT_IDS:
            original = resources.resolve(reference)
            path = self.put(reference.removeprefix('CANONICAL_STARTERS/'), original.replace(b'\n', b'\r\n'))
            self.assertEqual(server.get_state(self.binding), {'controlPlane': self.expected})
            path.write_bytes(path.read_bytes() + b'\r\nChanged governance meaning\r\n')
            with self.assertRaises(access.AccessError):
                server.get_state(self.binding)
            path.write_bytes(original)

    def test_T08_binding_identity_and_traversal_rejected(self):
        for binding in (None, str(self.root), self.root,
                        access.RootBinding(self.root, self.binding.device, self.binding.inode + 1)):
            with self.assertRaises((ValueError, OSError)):
                shared_tools.SharedTools('ADAPT-FW-0011', binding)
        self.config.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.root / '..' / 'instance')}))
        with self.assertRaises(ValueError):
            access.load_root(str(self.config))
        junction = self.base / 'escape'
        result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(junction), str(self.root)], capture_output=True)
        self.assertEqual(result.returncode, 0)
        try:
            with self.assertRaises(ValueError):
                shared_tools.SharedTools('ADAPT-FW-0011', access.RootBinding(junction, self.binding.device, self.binding.inode))
        finally:
            junction.rmdir()

    def test_T09_T10_independent_roots_and_readonly_observation(self):
        other = self.base / 'other'
        cp = other / '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
        cp.parent.mkdir(parents=True)
        expected = {**self.expected, 'ProjectName': 'Independent B', 'Blocked': 'YES', 'ActiveBlockers': 'BLK-B'}
        cp.write_text(document(expected), encoding='utf-8')
        other_config = self.base / 'other.json'
        other_config.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(other)}))
        bound = access.load_root(str(other_config))
        before = inventory(self.base)
        for _ in range(3):
            self.assertEqual(server.get_state(self.binding), {'controlPlane': self.expected})
            self.assertEqual(server.get_state(bound), {'controlPlane': expected})
        self.assertEqual(before, inventory(self.base))

    def test_T12_installed_outside_checkout(self):
        self.assertTrue(Path(shared_tools.__file__).is_relative_to(Path(os.environ['ADAPT_M032_INSTALLED_ROOT'])))
        self.assertNotIn('worktree', str(Path(shared_tools.__file__)))


if __name__ == '__main__':
    unittest.main()
