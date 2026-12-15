"""Verified installed FW-0011 tool pair; never import instance-local code.

The canonical implementations remain build-time copies of the sole framework
sources. A trusted launch declares the instance root; hashes do not grant human
authority, adoption or permission to mutate it.
"""
from pathlib import Path
import re

from .access import AccessError, MissingArtifact, RootBinding, read_exact
from .framework_resources import FrameworkResources

TOOL_IDS = ('TOOLS/supporting_modules/state_reader.py',
            'TOOLS/supporting_modules/operation_guard.py')
CONTRACT_IDS = ('CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/CONTROL_PLANE_SCHEMA.md',
                'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/STOP_RULES.md')
# These files can affect standalone interpretation or declare its distribution.
LOCAL_IDS = (*TOOL_IDS, 'TOOLS/supporting_modules/__init__.py', 'TOOLS/MANIFEST.json', *CONTRACT_IDS)


def verified_reader(framework_version):
    resources = FrameworkResources(framework_version)
    package = Path(__file__).parent
    for reference in TOOL_IDS:
        if read_exact(package / Path(reference).name, 2 * 1024 * 1024) != resources.resolve(reference):
            raise AccessError('Shared implementation identity mismatch')
    for reference in CONTRACT_IDS:
        resources.resolve(reference)
    # Static package imports only, after verifying the installed implementation.
    from . import state_reader, operation_guard
    if (Path(state_reader.__file__) != package / 'state_reader.py'
            or Path(operation_guard.__file__) != package / 'operation_guard.py'
            or state_reader.operation_guard is not operation_guard):
        raise AccessError('Unexpected shared implementation binding')
    return state_reader


class SharedTools:
    """One explicit framework version and one launch-approved instance binding.

    Optional local copies are inspected as data, never imported or executed.
    Missing executables are allowed: they were never dependencies of adapt_state.
    Present incompatible copies/contracts fail closed rather than being overridden.
    """
    def __init__(self, framework_version, binding, framework_binding=None):
        if not isinstance(binding, RootBinding):
            raise AccessError('Explicit instance binding is required')
        self.binding = binding
        self.framework_binding = framework_binding
        from .framework_v12_identity import FW0012_VERSION
        if framework_version == FW0012_VERSION and framework_binding is None:
            raise AccessError('FW-0012 state requires an explicit instance binding')
        if framework_binding is not None and framework_binding.framework_version != framework_version:
            raise AccessError('Conflicting framework version bindings')
        self.resources = FrameworkResources(framework_version)
        self.reader = verified_reader(framework_version)
        self.validate()

    def validate(self):
        self.binding.validate()
        if self.framework_binding is not None and self.framework_binding.resolution_mode == 'STANDALONE':
            from .shared_instance import instance_selection
            if instance_selection(self.binding.path) != self.framework_binding.record():
                raise AccessError('Conflicting candidate instance resource binding')
        if self.framework_binding is not None and self.framework_binding.resolution_mode != 'STANDALONE':
            bundle = self.framework_binding.bundle('state-inspection', self.binding)
            schema = next(item['text'] for item in bundle['resources'] if item['resourceId'] == CONTRACT_IDS[0])
            if tuple(re.findall(r'^### ([A-Za-z][A-Za-z0-9]*)$', schema, re.M)) != self.reader.FIELDS:
                raise AccessError('Bound contract and shared reader schema conflict')
        for reference in LOCAL_IDS:
            if self.framework_binding is not None and self.framework_binding.resolution_mode != 'STANDALONE' and reference in CONTRACT_IDS:
                continue  # The bound contract consumer already verified precedence.
            local = reference.removeprefix('CANONICAL_STARTERS/')
            try:
                data = read_exact(self.binding.path / local, 2 * 1024 * 1024, binding=self.binding)
            except MissingArtifact:
                continue
            expected = self.resources.resolve(reference)
            if reference in CONTRACT_IDS:
                # Standalone text readers normalize Windows newlines. Formatting
                # alone is not a semantic customization; code remains byte-exact.
                data = data.replace(b'\r\n', b'\n')
                expected = expected.replace(b'\r\n', b'\n')
            if data != expected:
                raise AccessError('Incompatible instance-local shared-tool dependency')
        self.binding.validate()
