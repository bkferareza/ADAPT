"""M03.3 installed contracts: pinned public FW bytes and literal state fixtures."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import unittest
import uuid
from unittest.mock import patch

from adapt_mcp import framework_binding as fw, server
from adapt_mcp.access import AccessError, load_root
from adapt_mcp.launch import load_launch
from adapt_mcp.framework_resources import FrameworkResources, RESOURCE_MANIFEST_SHA256
from test_runtime import values, document, inventory, EXPECTED_FIELDS
from test_preparation import Session


def binding_record():
    return {'frameworkVersion': 'ADAPT-FW-0011', 'resourceManifestSha256': RESOURCE_MANIFEST_SHA256,
            'resolutionMode': 'SHARED_IMMUTABLE', 'runtimeCapabilities': list(fw.CAPABILITIES)}


class FrameworkBindingTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.environ['ADAPT_M033_EVIDENCE']) / (self._testMethodName + '-' + uuid.uuid4().hex[:8])
        self.base.mkdir(parents=True)
        self.root = self.base / 'instance'
        cp = self.root / '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'
        cp.parent.mkdir(parents=True)
        self.expected = values('blocked')
        cp.write_text(document(self.expected), encoding='utf-8')
        for reference in ('02_DIRECTOR_LANE/DECISION_LOG.md', '05_VALIDATION/VALIDATION_EVIDENCE.md',
                          '06_HANDOFFS/ACTIVE/LOCAL.md', '08_TEMPLATES/VALIDATION_REPORT_TEMPLATE.md'):
            path = self.root / reference
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'Instance-specific material; must remain local and unchanged.\r\n')
        self.config = self.base / 'trusted.json'
        self.record = {'schemaVersion': 4, 'instanceRoot': str(self.root), 'frameworkBinding': binding_record()}
        self.write(self.record)
        self.bound = load_launch(str(self.config))

    def write(self, record):
        self.config.write_text(json.dumps(record), encoding='utf-8')

    def test_T01_T04_explicit_manifest_and_published_bytes(self):
        self.assertEqual(self.bound.framework.manifest_sha256, '0fdce9b95c708cc8459b42bf4c1701bca0b70d9fba9d02b9c024ec1c931077c8')
        expected = json.loads((Path(__file__).with_name('fixtures') / 'fw0011_resource_manifest.json').read_text())['files']
        for consumer in fw.CONSUMERS:
            bundle = self.bound.framework.bundle(consumer, self.bound.instance)
            self.assertEqual(bundle['frameworkVersion'], 'ADAPT-FW-0011')
            for item in bundle['resources']:
                data = item['text'].encode('utf-8')
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected[item['resourceId']])
                self.assertEqual(data, (Path(os.environ['ADAPT_M033_ORACLE']) / item['resourceId']).read_bytes())

    def test_T02_T03_T11_invalid_missing_conflicting_and_unsupported_bindings(self):
        cases = [{'schemaVersion': 4, 'instanceRoot': str(self.root)}]
        for field in binding_record():
            changed = deepcopy(self.record); del changed['frameworkBinding'][field]; cases.append(changed)
        for key, value in [('frameworkVersion', 'ADAPT-FW-0010'), ('frameworkVersion', 'latest'),
                           ('frameworkVersion', None), ('resourceManifestSha256', '0' * 64),
                           ('resolutionMode', 'LOCAL_FIRST'), ('runtimeCapabilities', []),
                           ('runtimeCapabilities', list(fw.CAPABILITIES) * 2), ('runtimeCapabilities', ['unknown'])]:
            changed = deepcopy(self.record); changed['frameworkBinding'][key] = value; cases.append(changed)
        changed = deepcopy(self.record); changed['frameworkBinding']['extra'] = 'ambiguous'; cases.append(changed)
        for value in cases:
            self.write(value)
            with self.assertRaises(ValueError):
                load_launch(str(self.config))
        self.config.write_text('{"schemaVersion":4,"schemaVersion":1}', encoding='utf-8')
        with self.assertRaises(ValueError):
            load_launch(str(self.config))

    def test_T05_deterministic_consumer_uses_shared_contract_without_local_bytes(self):
        self.assertFalse((self.root / '15_COMMANDS_AND_DRIVERS').exists())

    def test_T03_local_framework_declaration_cannot_conflict_or_be_ambiguous(self):
        path = self.root / '00_FRAMEWORK/ADAPT_FRAMEWORK.md'
        path.parent.mkdir(parents=True)
        for header in ('VERSION: ADAPT-FW-0010\n', 'VERSION: ADAPT-FW-0011\nVERSION: ADAPT-FW-0010\n',
                       'VERSION: {{ADAPT_VERSION}}\n'):
            path.write_text(header)
            with self.assertRaisesRegex(fw.FrameworkConflict, 'INSTANCE_FRAMEWORK_VERSION_CONFLICT'):
                self.bound.framework.bundle('state-inspection', self.bound.instance)
        path.write_text('VERSION: ADAPT-FW-0011\n')
        self.bound.framework.bundle('state-inspection', self.bound.instance)
        before = inventory(self.root)
        # Capture actual resolver reads without replacing their semantics.
        original = FrameworkResources.resolve
        seen = []
        def resolve(resources, reference):
            seen.append(reference)
            return original(resources, reference)
        with patch.object(FrameworkResources, 'resolve', resolve):
            self.assertEqual(server.dispatch_tool(self.bound, {'name': 'adapt_state', 'arguments': {}}), {'controlPlane': self.expected})
        self.assertIn(fw.CONSUMERS['state-inspection'][0], seen)
        self.assertEqual(inventory(self.root), before)
        self.assertFalse((self.root / '15_COMMANDS_AND_DRIVERS').exists())

    def test_T07_bounded_allowlist_and_no_arbitrary_roots(self):
        for uri in ('file:///D:/private', fw.PREFIX + '../state-inspection', fw.PREFIX + 'unknown',
                    fw.PREFIX + 'state-inspection?root=D:/private', fw.PREFIX + 'state-inspection/extra',
                    fw.PREFIX + '%2e%2e/state-inspection', '', None):
            with self.assertRaises(ValueError):
                self.bound.framework.read_uri(uri, self.bound.instance)
        with self.assertRaises(ValueError):
            self.bound.framework.bundle('state-inspection', self.root)
        for reference in ('CANONICAL_STARTERS/02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md',
                          'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/ACTION_PROMPT_DIRECTOR.md'):
            with self.assertRaises(ValueError):
                FrameworkResources('ADAPT-FW-0011').template_source(reference)

    def test_T08_conflict_is_specific_and_never_overridden(self):
        reference = fw.CONSUMERS['state-inspection'][0]
        path = self.root / reference.removeprefix('CANONICAL_STARTERS/')
        path.parent.mkdir(parents=True)
        canonical = FrameworkResources('ADAPT-FW-0011').resolve(reference)
        path.write_bytes(canonical.replace(b'\n', b'\r\n'))
        self.assertEqual(server.dispatch_tool(self.bound, {'name': 'adapt_state', 'arguments': {}}), {'controlPlane': self.expected})
        path.write_bytes(canonical + b'\nApproved local customization; never silently override.\n')
        before = inventory(self.root)
        with self.assertRaisesRegex(fw.FrameworkConflict, 'LOCAL_RESOURCE_CONFLICT:'):
            self.bound.framework.bundle('state-inspection', self.bound.instance)
        with self.assertRaises(ValueError):
            server.dispatch_tool(self.bound, {'name': 'adapt_state', 'arguments': {}})
        self.assertEqual(inventory(self.root), before)

    def test_T09_template_source_distinct_from_local_materialization(self):
        before = inventory(self.root)
        bundle = self.bound.framework.bundle('bounded-validation', self.bound.instance)
        template = next(item for item in bundle['resources'] if item['kind'] == 'TEMPLATE_SOURCE')
        self.assertIn('{{VALIDATION_SCOPE}}', template['text'])
        self.assertNotEqual(template['text'].encode(), (self.root / '08_TEMPLATES/VALIDATION_REPORT_TEMPLATE.md').read_bytes())
        self.assertEqual(before, inventory(self.root))

    def test_T10_independent_bindings_and_standalone_not_adopted(self):
        standalone = self.base / 'standalone.json'
        standalone.write_text(json.dumps({'schemaVersion': 1, 'instanceRoot': str(self.root)}))
        legacy = load_launch(str(standalone))
        self.assertIsNone(legacy.framework)
        self.assertEqual(server.dispatch_tool(legacy, {'name': 'adapt_state', 'arguments': {}}), {'controlPlane': self.expected})
        other = self.base / 'other'
        cp = other / '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md'; cp.parent.mkdir(parents=True)
        expected = {**self.expected, 'ProjectName': 'Independent M03.3 B'}
        cp.write_text(document(expected), encoding='utf-8')
        second = self.base / 'second.json'
        second.write_text(json.dumps({**self.record, 'instanceRoot': str(other)}))
        bound = load_launch(str(second))
        for _ in range(2):
            self.assertEqual(server.dispatch_tool(bound, {'name': 'adapt_state', 'arguments': {}}), {'controlPlane': expected})
            self.assertEqual(server.dispatch_tool(self.bound, {'name': 'adapt_state', 'arguments': {}}), {'controlPlane': self.expected})

    def test_T13_installed_mcp_resource_protocol_and_response_limits(self):
        before = inventory(self.root)
        client = Session(self.config, self.base / 'wire')
        try:
            client.initialize()
            listing = client.request('resources/list', {})['result']['resources']
            self.assertEqual({item['uri'] for item in listing}, {fw.PREFIX + name for name in fw.CONSUMERS})
            for consumer in fw.CONSUMERS:
                result = client.request('resources/read', {'uri': fw.PREFIX + consumer})
                content = result['result']['contents'][0]
                self.assertLessEqual(len(content['text'].encode('utf-8')), fw.MAX_BUNDLE_BYTES)
                self.assertEqual(json.loads(content['text'])['consumer'], consumer)
            rejected = client.request('resources/read', {'uri': 'file:///private'})
            self.assertEqual(rejected['error']['code'], -32602)
            self.assertNotIn(str(self.root), json.dumps(rejected))
        finally:
            client.close()
        with patch.object(fw, 'MAX_BUNDLE_BYTES', 1):
            with self.assertRaisesRegex(ValueError, 'EXCEEDS_LIMIT'):
                self.bound.framework.bundle('bounded-validation', self.bound.instance)
        self.assertEqual(inventory(self.root), before)

    def test_T13_actual_mcp_conflict_error_has_only_allowlisted_identifier(self):
        client = Session(self.config, self.base / 'wire')
        try:
            client.initialize()
            reference = fw.CONSUMERS['bounded-validation'][1]
            path = self.root / reference.removeprefix('CANONICAL_STARTERS/')
            path.parent.mkdir(parents=True)
            path.write_text('Private incompatible local content; must never echo this body.')
            result = client.request('resources/read', {'uri': fw.PREFIX + 'bounded-validation'})
            self.assertEqual(result['error']['message'], 'LOCAL_RESOURCE_CONFLICT:' + reference)
            self.assertNotIn('Private incompatible', json.dumps(result))
        finally:
            client.close()


if __name__ == '__main__':
    unittest.main()
