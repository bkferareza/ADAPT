"""Internal, read-only FW resource resolution; hashes are not authority tokens.

The existing scaffold_data bundle remains the sole canonical content source.
Classification describes actual destination use, not whether package bytes happen
to be generic. This module provides no instance-path, download or execution API.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

from .access import canonical_path, read_exact, strict_object

FRAMEWORK_VERSION = 'ADAPT-FW-0011'
FRAMEWORK_COMMIT = 'e60a08d90b08c6cf232339391c4069a23c91513e'
# Exact manifest distributed with published FW-0011 / MCP 0.2.0.
RESOURCE_MANIFEST_SHA256 = '0fdce9b95c708cc8459b42bf4c1701bca0b70d9fba9d02b9c024ec1c931077c8'
CLASSIFICATION_SHA256 = '3eef5af0bc32f0c5951fbc68bab7d669ee7282dfc35bfbd87c3b123e54158e91'
CLASSIFICATIONS = frozenset({'SHARED_IMMUTABLE', 'INSTANCE_MUTABLE',
                           'TEMPLATE_MATERIALIZED', 'INSTANCE_BOUND', 'UNRESOLVED'})


def framework_spec(version):
    from .framework_v12_identity import (FW0012_VERSION, FW0012_COMMIT,
        FW0012_MANIFEST_SHA256, FW0012_CLASSIFICATION_SHA256)
    if type(version) is str and version == FRAMEWORK_VERSION:
        return FRAMEWORK_COMMIT, RESOURCE_MANIFEST_SHA256, CLASSIFICATION_SHA256, 'scaffold_data', 'framework_resources.json', 140
    if type(version) is str and version == FW0012_VERSION:
        return FW0012_COMMIT, FW0012_MANIFEST_SHA256, FW0012_CLASSIFICATION_SHA256, 'fw0012_data', 'fw0012_framework_resources.json', 141
    raise ResourceError('Missing or unsupported framework version')


class ResourceError(ValueError):
    """Unavailable, unsupported, unsafe or integrity-invalid packaged resource."""


def decode(data, maximum):
    # Resolve identities without importing the tool whose identity is being checked.
    _require(isinstance(data, bytes) and len(data) <= maximum, 'Resource metadata exceeds its bound')
    return json.loads(data.decode('utf-8'), object_pairs_hook=strict_object)


@dataclass(frozen=True)
class ResourceIdentity:
    resource_id: str
    framework_version: str
    framework_commit: str
    sha256: str
    classification: str
    consumers: tuple[str, ...]
    constraints: tuple[str, ...]
    reason: str


def _require(condition, message):
    if not condition:
        raise ResourceError(message)


class FrameworkResources:
    """Select an explicit supported version; never use a latest-version fallback.

    _resource_root preserves the scaffold's internal fixture injection point.
    It is not exposed to CLI arguments or MCP tools. Only the exact pinned bundle
    is accepted there; a caller-supplied manifest cannot authorize new content.
    """
    def __init__(self, framework_version, *, _resource_root=None):
        commit, manifest_hash, classification_hash, directory, annotation, count = framework_spec(framework_version)
        self.framework_version, self.framework_commit, self.manifest_sha256 = framework_version, commit, manifest_hash
        root = Path(_resource_root) if _resource_root is not None else Path(__file__).with_name(directory)
        try:
            self._root = canonical_path(str(root))
            raw = read_exact(self._root / 'RESOURCE_MANIFEST.json', 256 * 1024)
            manifest = decode(raw, 256 * 1024)
            _require(type(manifest) is dict and manifest.get('frameworkVersion') == framework_version
                     and manifest.get('frameworkCommit') == commit,
                     'Incompatible pinned framework resources')
            _require(hashlib.sha256(raw).hexdigest() == manifest_hash,
                     'Canonical template identity mismatch: resource manifest')
            annotations_raw = read_exact(Path(__file__).with_name(annotation), 512 * 1024)
            _require(hashlib.sha256(annotations_raw).hexdigest() == classification_hash,
                     'Resource classification identity mismatch')
            annotations = decode(annotations_raw, 512 * 1024)
            _require(annotations['schemaVersion'] == 1 and annotations['frameworkVersion'] == framework_version
                     and annotations['frameworkCommit'] == commit
                     and annotations['resourceManifestSha256'] == manifest_hash,
                     'Incompatible resource classification')
            files = manifest['files']
            _require(type(files) is dict and len(files) == count and set(files) == set(annotations['resources']),
                     'Resource classification inventory mismatch')
            identities = []
            for name in sorted(files):
                item = annotations['resources'][name]
                _require(item['classification'] in CLASSIFICATIONS and item['sha256'] == files[name],
                         'Resource classification binding mismatch')
                identities.append(ResourceIdentity(name, framework_version, commit, files[name],
                                  item['classification'], tuple(item['consumers']), tuple(item['constraints']), item['reason']))
            self._identities = tuple(identities)
            self._manifest_bytes = raw
        except ResourceError:
            raise
        except (OSError, ValueError, TypeError, KeyError):
            raise ResourceError('Packaged framework resource is unavailable or invalid') from None

    def inventory(self):
        """Immutable identity and classification records, deterministically ordered."""
        return self._identities

    def describe(self, resource_id):
        # Membership is exact and case-sensitive before any caller-derived IO.
        _require(type(resource_id) is str and re.fullmatch(r'[A-Za-z0-9_./-]+', resource_id)
                 and all(part not in {'', '.', '..'} for part in resource_id.split('/')),
                 'Unsafe resource identifier')
        for identity in self._identities:
            if identity.resource_id == resource_id:
                return identity
        raise ResourceError('Unknown packaged resource identifier')

    def _read_source(self, identity):
        try:
            data = read_exact(self._root / identity.resource_id, 2 * 1024 * 1024)
        except (OSError, ValueError):
            raise ResourceError('Packaged framework resource is unavailable or unsafe') from None
        _require(hashlib.sha256(data).hexdigest() == identity.sha256,
                 'Canonical template identity mismatch: packaged resource')
        return data

    def resolve(self, resource_id):
        """Read shared immutable bytes; never accept a local record as shared truth."""
        identity = self.describe(resource_id)
        _require(identity.classification == 'SHARED_IMMUTABLE',
                 'Resource is not shared immutable material')
        return self._read_source(identity)

    def template_source(self, resource_id):
        """Canonical form source only; never a materialized local report/approval."""
        identity = self.describe(resource_id)
        _require(identity.classification == 'TEMPLATE_MATERIALIZED'
                 and resource_id.startswith('CANONICAL_STARTERS/08_TEMPLATES/'),
                 'Resource is not an eligible canonical template source')
        return self._read_source(identity)

    def materialization_sources(self):
        """Verified canonical inputs to existing scaffolding, not shared live state.

        Includes starters for mutable and bound artifacts solely for the existing
        renderer. All live records remain in their original instance locations.
        Return fresh mappings so callers cannot change subsequent resolutions.
        """
        return ({identity.resource_id: self._read_source(identity) for identity in self._identities},
                decode(self._manifest_bytes, 256 * 1024))
