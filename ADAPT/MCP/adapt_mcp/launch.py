"""One trusted launch binding. MCP arguments never choose filesystem roots."""
from dataclasses import dataclass
import json
from pathlib import Path

from .access import (AccessError, MAX_CONFIG, RootBinding, canonical_path, load_root,
                     read_exact, reject_links, strict_object)
from .scaffold import PATH_PARAMETERS


@dataclass(frozen=True)
class LaunchBinding:
    instance: RootBinding | None
    paths: dict | None = None
    workspace: RootBinding | None = None
    project: RootBinding | None = None
    target: RootBinding | None = None
    creation: object | None = None
    framework: object | None = None
    selection: dict | None = None

    def validate(self):
        if self.selection is not None:
            from .framework_binding import FrameworkBinding
            FrameworkBinding.load(self.selection)
        if self.framework is not None:
            if self.instance is None:
                raise AccessError('Shared framework requires an instance binding')
            self.instance.validate()
            self.framework.validate()
        for root in (self.workspace, self.project, self.target):
            if root is not None:
                root.validate()
        if self.paths is not None:
            reject_links(Path(self.paths['target']), missing_ok=True)
            canonical_path(self.paths['document'])


def bind_directory(path):
    path = canonical_path(path)
    if not path.is_dir():
        raise AccessError('Configured binding is not a directory')
    info = path.stat()
    return RootBinding(path, info.st_dev, info.st_ino)


def load_launch(config_path):
    path = canonical_path(config_path)
    try:
        config = json.loads(read_exact(path, MAX_CONFIG).decode('utf-8'), object_pairs_hook=strict_object)
        if type(config) is not dict or type(config.get('schemaVersion')) is not int:
            raise AccessError('Invalid trusted launch configuration')
        if config['schemaVersion'] == 1:
            return LaunchBinding(instance=load_root(config_path))
        if config['schemaVersion'] == 4:
            if set(config) != {'schemaVersion', 'instanceRoot', 'frameworkBinding'}:
                raise AccessError('Shared launch requires an explicit framework binding')
            instance = bind_directory(config['instanceRoot'])
            if path.is_relative_to(instance.path):
                raise AccessError('Trusted configuration must be outside the instance')
            from .framework_binding import FrameworkBinding
            framework = FrameworkBinding.load(config['frameworkBinding'])
            if framework.resolution_mode == 'STANDALONE':
                from .shared_instance import instance_selection
                if instance_selection(instance.path) != framework.record():
                    raise AccessError('Conflicting candidate bindings')
            else:
                framework.bundle('state-inspection', instance)
            return LaunchBinding(instance=instance, framework=framework)
        expected = {'schemaVersion', 'scaffoldBinding'}
        selection = config.get('frameworkSelection')
        if 'frameworkSelection' in config:
            from .scaffold import engine_for
            if type(selection) is not dict:
                raise AccessError('Explicit candidate framework selection is required')
            engine_for(selection)
            expected.add('frameworkSelection')
        if config['schemaVersion'] == 3:
            expected.add('creationAuthorization')
        if config['schemaVersion'] not in {2, 3} or set(config) != expected:
            raise AccessError('Invalid trusted launch configuration')
        paths = config['scaffoldBinding']
        if (type(paths) is not dict or set(paths) != PATH_PARAMETERS or
                any(not isinstance(value, str) or not value or len(value) > 1024 for value in paths.values())):
            raise AccessError('Invalid trusted scaffold binding')
        workspace = bind_directory(paths['workspace'])
        project = bind_directory(paths['projectDirectory'])
        document = canonical_path(paths['document'])
        if not document.is_file() or not document.is_relative_to(project.path):
            raise AccessError('Project document is outside its configured root')
        raw = paths['target']
        target = Path(raw)
        if (not target.is_absolute() or target.parent != workspace.path or target.name in {'', '.', '..'}
                or any(part in {'.', '..'} for part in raw.replace('\\', '/').split('/'))
                or target.is_relative_to(project.path) or project.path.is_relative_to(target)):
            raise AccessError('Target is outside the single authorized output parent')
        reject_links(target, missing_ok=True)
        existing = bind_directory(raw) if target.exists() else None
        if any(path.is_relative_to(root) for root in (workspace.path, project.path, target)):
            raise AccessError('Trusted launch configuration must be outside all bound roots')
        # Final lexical, resource-target and placement checks are also performed by
        # the same engine parameter validator on every plan call.
        paths = {**paths, 'workspace': str(workspace.path), 'projectDirectory': str(project.path),
                 'document': str(document), 'target': str(target)}
        binding = LaunchBinding(instance=existing, paths=paths, workspace=workspace, project=project, target=existing, selection=selection)
        if config['schemaVersion'] == 3:
            from dataclasses import replace
            from .creation import load_creation
            binding = replace(binding, creation=load_creation(config['creationAuthorization'], binding))
        return binding
    except (KeyError, TypeError, ValueError, OSError):
        raise AccessError('Invalid trusted launch configuration') from None
