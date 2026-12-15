"""Opt-in, read-only consumer bundles; no instance authority or adoption record."""
from dataclasses import dataclass
import json
from types import MappingProxyType

from .access import AccessError, MissingArtifact, RootBinding, read_exact
from .framework_resources import FrameworkResources, FRAMEWORK_VERSION, RESOURCE_MANIFEST_SHA256
from .framework_v12_identity import FW0012_VERSION

FRAMEWORK_USE = 'EXPLICIT_OPERATOR_SELECTION'
ARRANGEMENT_CAPABILITY = 'framework-resource-arrangements-v1'
INSTANCE_BINDING = '.adapt-framework.json'

CAPABILITIES = ('shared-state-reader-v1', 'shared-contract-resources-v1')
PREFIX = 'adapt-framework://contracts/ADAPT-FW-0011/'
CONSUMERS = MappingProxyType({
    'state-inspection': (
        'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/CONTROL_PLANE_SCHEMA.md',
        'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/STOP_RULES.md'),
    'bounded-validation': (
        'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/STOP_RULES.md',
        'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md',
        'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/MUTATION_PERMISSION_MATRIX.md',
        'CANONICAL_STARTERS/08_TEMPLATES/VALIDATION_REPORT_TEMPLATE.md')})
MAX_BUNDLE_BYTES = 96 * 1024


def public_error(message):
    allowed = {'INVALID_FRAMEWORK_RESOURCE_REQUEST', 'UNKNOWN_FRAMEWORK_RESOURCE_URI',
               'FRAMEWORK_RESOURCE_UNAVAILABLE_OR_INVALID', 'CONTRACT_BUNDLE_EXCEEDS_LIMIT',
               'INSTANCE_FRAMEWORK_VERSION_CONFLICT', 'CONFLICTING_INSTANCE_FRAMEWORK_BINDING',
               'STANDALONE_HAS_NO_SHARED_CONTRACT_FALLBACK'}
    allowed.update('LOCAL_RESOURCE_CONFLICT:' + reference for values in CONSUMERS.values() for reference in values)
    return message if type(message) is str and message in allowed else 'Invalid or unsupported MCP request'


class FrameworkConflict(AccessError):
    """Static conflict codes may name only bounded canonical identifiers."""


@dataclass(frozen=True)
class FrameworkBinding:
    framework_version: str
    manifest_sha256: str
    resolution_mode: str
    capabilities: tuple[str, ...]
    framework_use: str | None = None

    @classmethod
    def load(cls, value):
        if type(value) is not dict:
            raise FrameworkConflict('INVALID_FRAMEWORK_BINDING')
        candidate = value.get('frameworkVersion') == FW0012_VERSION
        keys = {'frameworkVersion', 'resourceManifestSha256', 'resolutionMode', 'runtimeCapabilities'}
        if candidate:
            keys.add('frameworkUse')
        if set(value) != keys:
            raise FrameworkConflict('INVALID_FRAMEWORK_BINDING')
        if value['frameworkVersion'] not in {FRAMEWORK_VERSION, FW0012_VERSION}:
            raise FrameworkConflict('UNSUPPORTED_FRAMEWORK_VERSION')
        resources = FrameworkResources(value['frameworkVersion'])
        if value['resourceManifestSha256'] != resources.manifest_sha256:
            raise FrameworkConflict('FRAMEWORK_MANIFEST_CONFLICT')
        expected_caps = set(CAPABILITIES)
        modes = {'SHARED_IMMUTABLE'}
        if candidate:
            if value['frameworkUse'] != FRAMEWORK_USE:
                raise FrameworkConflict('EXPLICIT_FRAMEWORK_SELECTION_REQUIRED')
            modes = {'STANDALONE', 'SHARED_RUNTIME'}
            expected_caps = {ARRANGEMENT_CAPABILITY}
            if value['resolutionMode'] == 'SHARED_RUNTIME':
                expected_caps.update(CAPABILITIES)
        caps = value['runtimeCapabilities']
        if (value['resolutionMode'] not in modes or type(caps) is not list
                or len(caps) != len(expected_caps) or any(type(item) is not str for item in caps)
                or set(caps) != expected_caps):
            raise FrameworkConflict('UNSUPPORTED_RESOLUTION_MODE_OR_CAPABILITIES')
        FrameworkResources(value['frameworkVersion'])
        return cls(value['frameworkVersion'], value['resourceManifestSha256'], value['resolutionMode'], tuple(sorted(caps)), value.get('frameworkUse'))

    def record(self):
        result = {'frameworkVersion': self.framework_version, 'resourceManifestSha256': self.manifest_sha256,
                  'resolutionMode': self.resolution_mode, 'runtimeCapabilities': list(self.capabilities)}
        if self.framework_use is not None:
            result['frameworkUse'] = self.framework_use
        return result

    @property
    def prefix(self):
        return 'adapt-framework://contracts/' + self.framework_version + '/'

    def validate(self):
        # Validate even a manually constructed internal binding; no version fallback.
        FrameworkBinding.load(self.record())

    def bundle(self, consumer, instance):
        if type(consumer) is not str or consumer not in CONSUMERS or not isinstance(instance, RootBinding):
            raise FrameworkConflict('UNKNOWN_CONSUMER_OR_INSTANCE_BINDING')
        self.validate()
        instance.validate()
        if self.framework_version == FW0012_VERSION:
            from .shared_instance import instance_selection
            if instance_selection(instance.path) != self.record():
                raise FrameworkConflict('CONFLICTING_INSTANCE_FRAMEWORK_BINDING')
            if self.resolution_mode != 'SHARED_RUNTIME':
                raise FrameworkConflict('STANDALONE_HAS_NO_SHARED_CONTRACT_FALLBACK')
        try:
            declaration = read_exact(instance.path / '00_FRAMEWORK/ADAPT_FRAMEWORK.md',
                                     2 * 1024 * 1024, binding=instance)
        except MissingArtifact:
            declaration = None
        if declaration is not None:
            versions = [line.removeprefix('VERSION: ') for line in declaration.decode('utf-8-sig').splitlines()
                        if line.startswith('VERSION: ')]
            if versions != [self.framework_version]:
                raise FrameworkConflict('INSTANCE_FRAMEWORK_VERSION_CONFLICT')
        resources = FrameworkResources(self.framework_version)
        items = []
        references = CONSUMERS[consumer] + (('RESOURCE_RESOLUTION_CONTRACT.md',) if self.framework_version == FW0012_VERSION else ())
        for reference in references:
            identity = resources.describe(reference)
            template = identity.classification == 'TEMPLATE_MATERIALIZED'
            data = resources.template_source(reference) if template else resources.resolve(reference)
            if not template:
                # Inspection is solely for conflict detection. Effective bytes
                # always come from the bound package, never from the local copy.
                try:
                    local = read_exact(instance.path / reference.removeprefix('CANONICAL_STARTERS/'),
                                       2 * 1024 * 1024, binding=instance)
                except MissingArtifact:
                    local = None
                if local is not None and local.replace(b'\r\n', b'\n') != data.replace(b'\r\n', b'\n'):
                    raise FrameworkConflict('LOCAL_RESOURCE_CONFLICT:' + reference)
            items.append({'resourceId': reference, 'sha256': identity.sha256,
                'kind': 'TEMPLATE_SOURCE' if template else 'SHARED_IMMUTABLE', 'text': data.decode('utf-8')})
        instance.validate()
        result = {'consumer': consumer, 'frameworkVersion': self.framework_version,
                  'resourceManifestSha256': self.manifest_sha256, 'resources': items,
                  'authority': 'REFERENCE_ONLY_NO_APPROVAL_OR_MUTATION_AUTHORITY'}
        encoded = json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        if len(encoded) > MAX_BUNDLE_BYTES:
            raise FrameworkConflict('CONTRACT_BUNDLE_EXCEEDS_LIMIT')
        return result

    def read_uri(self, uri, instance):
        if type(uri) is not str or uri not in {self.prefix + name for name in CONSUMERS}:
            raise FrameworkConflict('UNKNOWN_FRAMEWORK_RESOURCE_URI')
        return self.bundle(uri.removeprefix(self.prefix), instance)
