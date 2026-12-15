"""Version-pinned read-through for one immutable governing input; no writer API."""
import json
from pathlib import Path

from .access import AccessError, RootBinding, canonical_path, read_exact, strict_object
from .framework_binding import (FrameworkBinding, FW0012_VERSION, FRAMEWORK_USE,
                                ARRANGEMENT_CAPABILITY, CAPABILITIES, INSTANCE_BINDING)
from .framework_resources import FrameworkResources

OMISSIONS = ('15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md', 'TOOLS/supporting_modules/__init__.py')


def selection(mode, framework_use):
    resources = FrameworkResources(FW0012_VERSION)
    caps = [ARRANGEMENT_CAPABILITY] + (list(CAPABILITIES) if mode == 'SHARED_RUNTIME' else [])
    return FrameworkBinding.load({'frameworkVersion': FW0012_VERSION,
        'resourceManifestSha256': resources.manifest_sha256, 'resolutionMode': mode,
        'runtimeCapabilities': caps, 'frameworkUse': framework_use}).record()


def instance_selection(root):
    root = canonical_path(str(root))
    info = root.stat()
    binding = RootBinding(root, info.st_dev, info.st_ino)
    record = json.loads(read_exact(root / INSTANCE_BINDING, 8192, binding=binding), object_pairs_hook=strict_object)
    declared = FrameworkBinding.load(record)
    if declared.framework_version != FW0012_VERSION or declared.framework_use != FRAMEWORK_USE:
        raise AccessError('FW-0012 instance binding is absent or incompatible')
    binding.validate()
    return declared.record()


def read_contract(root, reference):
    if reference != OMISSIONS[0]:
        raise AccessError('Unsupported shared governing input')
    record = instance_selection(root)
    if record['resolutionMode'] != 'SHARED_RUNTIME':
        raise AccessError('Shared governing input requires explicit shared arrangement')
    root = canonical_path(str(root)); info = root.stat()
    bundle = FrameworkBinding.load(record).bundle('bounded-validation', RootBinding(root, info.st_dev, info.st_ino))
    return next(item['text'].encode('utf-8') for item in bundle['resources']
                if item['resourceId'] == 'CANONICAL_STARTERS/' + reference)
