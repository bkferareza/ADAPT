"""M03.1 installed acceptance; identity oracle is the published FW-0011 manifest."""
from collections import Counter
from dataclasses import FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import unittest
import uuid
from unittest.mock import patch

from adapt_mcp import framework_resources as resources

EXPECTED = Path(__file__).with_name('fixtures') / 'fw0011_resource_manifest.json'


class FrameworkResourceTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M031_EVIDENCE']) / (self._testMethodName + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.resolver = resources.FrameworkResources('ADAPT-FW-0011')
        self.published = json.loads(EXPECTED.read_text('utf-8'))

    def copied(self):
        destination = self.base / 'bundle'
        shutil.copytree(Path(resources.__file__).with_name('scaffold_data'), destination)
        return destination

    def test_T01_T02_complete_classification_and_independent_published_identities(self):
        inventory = self.resolver.inventory()
        self.assertEqual(len(inventory), 140)
        self.assertEqual({item.resource_id: item.sha256 for item in inventory}, self.published['files'])
        self.assertEqual(Counter(item.classification for item in inventory), {
            'SHARED_IMMUTABLE': 27, 'TEMPLATE_MATERIALIZED': 42, 'INSTANCE_MUTABLE': 46, 'INSTANCE_BOUND': 25})
        for item in inventory:
            self.assertEqual(item.framework_version, 'ADAPT-FW-0011')
            self.assertEqual(item.framework_commit, 'e60a08d90b08c6cf232339391c4069a23c91513e')
            self.assertTrue(item.consumers and item.constraints and item.reason)
        with self.assertRaises(FrozenInstanceError):
            inventory[0].classification = 'SHARED_IMMUTABLE'

    def test_T03_all_sources_and_shared_resources_deterministic(self):
        first, manifest = self.resolver.materialization_sources()
        second, _ = self.resolver.materialization_sources()
        self.assertEqual(first, second)
        self.assertEqual(manifest, self.published)
        self.assertEqual({name: hashlib.sha256(data).hexdigest() for name, data in first.items()}, self.published['files'])
        for item in self.resolver.inventory():
            if item.classification == 'SHARED_IMMUTABLE':
                self.assertEqual(self.resolver.resolve(item.resource_id), first[item.resource_id])
        first.clear()
        manifest['files'].clear()
        self.assertEqual(len(self.resolver.materialization_sources()[0]), 140)

    def test_T04_explicit_version_required_no_fallback(self):
        with self.assertRaises(TypeError):
            resources.FrameworkResources()
        for version in (None, '', 'latest', 'ADAPT-FW-0010', 'ADAPT-FW-0013', 'ADAPT-FW-0011 ', [], {}):
            with self.subTest(version=version), self.assertRaises(resources.ResourceError):
                resources.FrameworkResources(version)

    def test_T04_missing_resource_and_manifest_rejected(self):
        root = self.copied()
        (root / 'DEPLOYMENT_MODES.md').unlink()
        resolver = resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root)
        with self.assertRaises(resources.ResourceError):
            resolver.resolve('DEPLOYMENT_MODES.md')
        with self.assertRaises(resources.ResourceError):
            resolver.materialization_sources()
        (root / 'RESOURCE_MANIFEST.json').unlink()
        with self.assertRaises(resources.ResourceError):
            resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root)

    def test_T05_modified_resource_rejected_on_each_read(self):
        root = self.copied()
        resolver = resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root)
        resolver.resolve('DEPLOYMENT_MODES.md')
        (root / 'DEPLOYMENT_MODES.md').write_bytes(b'corrupted after first resolution')
        with self.assertRaisesRegex(resources.ResourceError, 'identity mismatch'):
            resolver.resolve('DEPLOYMENT_MODES.md')

    def test_T05_modified_manifest_cannot_authorize_new_content(self):
        root = self.copied()
        raw = (root / 'RESOURCE_MANIFEST.json').read_bytes()
        for name, value in [('frameworkVersion', 'ADAPT-FW-0012'), ('frameworkCommit', '0' * 40)]:
            manifest = json.loads(raw)
            manifest[name] = value
            (root / 'RESOURCE_MANIFEST.json').write_text(json.dumps(manifest))
            with self.assertRaises(resources.ResourceError):
                resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root)
        data = b'changed source with matching attacker-supplied hash'
        (root / 'DEPLOYMENT_MODES.md').write_bytes(data)
        manifest = json.loads(raw)
        manifest['files']['DEPLOYMENT_MODES.md'] = hashlib.sha256(data).hexdigest()
        (root / 'RESOURCE_MANIFEST.json').write_text(json.dumps(manifest))
        with self.assertRaisesRegex(resources.ResourceError, 'identity mismatch'):
            resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root)

    def test_T05_modified_classification_cannot_promote_live_state(self):
        original = resources.read_exact
        def altered(path, maximum):
            data = original(path, maximum)
            if path.name == 'framework_resources.json':
                return data.replace(b'INSTANCE_MUTABLE', b'SHARED_IMMUTABLE')
            return data
        with patch.object(resources, 'read_exact', side_effect=altered):
            with self.assertRaisesRegex(resources.ResourceError, 'classification identity mismatch'):
                resources.FrameworkResources('ADAPT-FW-0011')

    def test_T06_identifier_allowlist_before_io(self):
        for identifier in (None, [], '', '../DEPLOYMENT_MODES.md', '/DEPLOYMENT_MODES.md',
                           'CANONICAL_STARTERS/../DEPLOYMENT_MODES.md', 'TOOLS//adapt.py',
                           'TOOLS/./adapt.py', 'tools/adapt.py', 'D:/outside.txt', 'D:\\outside.txt',
                           'file:///outside', 'RESOURCE_MANIFEST.json', 'framework_resources.json',
                           '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md', 'DEPLOYMENT_MODES.md:stream',
                           'DEPLOYMENT_MODES.md\x00', 'DEPLOYMENT_MODES.md ', 'unknown.md'):
            with self.subTest(identifier=identifier), patch.object(resources, 'read_exact') as read:
                with self.assertRaises(resources.ResourceError):
                    self.resolver.resolve(identifier)
                read.assert_not_called()

    def test_T06_hardlinked_packaged_resource_rejected(self):
        root = self.copied()
        file = root / 'DEPLOYMENT_MODES.md'
        (self.base / 'alias.md').hardlink_to(file)
        with self.assertRaises(resources.ResourceError):
            resources.FrameworkResources('ADAPT-FW-0011', _resource_root=root).resolve('DEPLOYMENT_MODES.md')

    def test_T07_nonshared_artifacts_never_resolved_as_shared(self):
        boundary_cases = {
            'CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md': 'INSTANCE_MUTABLE',
            'CANONICAL_STARTERS/02_DIRECTOR_LANE/DECISION_LOG.md': 'INSTANCE_MUTABLE',
            'CANONICAL_STARTERS/05_VALIDATION/VALIDATION_EVIDENCE.md': 'INSTANCE_MUTABLE',
            'CANONICAL_STARTERS/08_TEMPLATES/HANDOFF_TEMPLATE.md': 'TEMPLATE_MATERIALIZED',
            'CANONICAL_STARTERS/00_FRAMEWORK/GOVERNANCE_RULES.md': 'TEMPLATE_MATERIALIZED',
            'CANONICAL_STARTERS/07_GUARDRAILS/SCOPE_GUARDRAIL.md': 'INSTANCE_BOUND',
            'CANONICAL_STARTERS/02_DIRECTOR_LANE/DIRECTOR_IDENTITY.md': 'INSTANCE_BOUND',
            'TOOLS/supporting_modules/operator.py': 'INSTANCE_BOUND',
            'VALIDATION/recovery_runtime.py': 'INSTANCE_BOUND',
            'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/CONTROL_PLANE_SCHEMA.md': 'SHARED_IMMUTABLE',
            'TOOLS/supporting_modules/operation_guard.py': 'SHARED_IMMUTABLE'}
        for identifier, expected in boundary_cases.items():
            self.assertEqual(self.resolver.describe(identifier).classification, expected)
        for item in self.resolver.inventory():
            if item.classification != 'SHARED_IMMUTABLE':
                with self.subTest(identifier=item.resource_id), self.assertRaises(resources.ResourceError):
                    self.resolver.resolve(item.resource_id)

    def test_T10_installed_without_checkout_imports(self):
        installed = Path(os.environ['ADAPT_M031_INSTALLED_ROOT'])
        self.assertTrue(Path(resources.__file__).is_relative_to(installed))
        self.assertFalse(Path.cwd().is_relative_to(Path(os.environ['ADAPT_M031_SOURCE'])))
        self.assertEqual(len(self.resolver.materialization_sources()[0]), 140)

    def test_T11_readonly_resolution_and_project_record_preservation(self):
        record = self.base / 'DECISION_LOG.md'
        record.write_bytes(b'Existing project decision; preserve exactly.\r\n')
        before = record.read_bytes()
        events = []
        active = True
        def audit(event, args):
            if not active:
                return
            if event == 'open' and len(args) >= 3 and isinstance(args[2], int):
                if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                    events.append(event)
            elif event.startswith('socket.') or event in {'os.remove','os.rename','os.mkdir','os.chmod','os.chown','subprocess.Popen','os.system'}:
                events.append(event)
        sys.addaudithook(audit)
        try:
            resolver = resources.FrameworkResources('ADAPT-FW-0011')
            resolver.materialization_sources()
            for item in resolver.inventory():
                if item.classification == 'SHARED_IMMUTABLE':
                    resolver.resolve(item.resource_id)
        finally:
            active = False
        self.assertEqual(events, [])
        self.assertEqual(record.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
