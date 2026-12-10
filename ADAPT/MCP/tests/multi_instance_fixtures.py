"""Synthetic independent repositories and operator profiles; test harness only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def inventory(root):
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.rglob('*') if path.is_file()}


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), '-c', 'core.fsmonitor=false', *args],
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return result.stdout


def projects(base):
    """A existing repo, B requirements-only/external storage, C existing/dual-write."""
    result = {}
    hooks = base / 'empty-hooks'
    hooks.mkdir()
    for label, name, mode, routing in [
        ('A', 'Aster Existing API', 'MODE_A_EXISTING_SOLUTION', 'PROTECTED_DEFAULT'),
        ('B', 'Boreal Requirements', 'MODE_B_REQUIREMENTS_ONLY', 'PROTECTED_DEFAULT'),
        ('C', 'Cygnus Existing Pipeline', 'MODE_A_EXISTING_SOLUTION', 'DUAL_WRITE'),
    ]:
        directory = base / label
        directory.mkdir()
        project = directory / 'application-repository'
        project.mkdir()
        document = project / 'requirements.md'
        document.write_text('# ' + name + '\nSynthetic operator input; extraction and acceptance remain pending.\n', encoding='utf-8')
        if mode.startswith('MODE_A'):
            (project / 'src').mkdir()
            (project / 'src/application.py').write_bytes(b'def answer():\r\n    return 42\r\n')
            (project / 'build.json').write_text('{"synthetic":true,"build":"not executed"}\n', encoding='utf-8')
            (project / '.gitignore').write_bytes(b'node_modules/\r\n__pycache__/\r\n')
        git(project, 'init')
        git(project, '-c', 'core.autocrlf=false', 'add', '.')
        git(project, '-c', 'core.hooksPath=' + str(hooks), '-c', 'commit.gpgsign=false',
            '-c', 'user.name=Synthetic ADAPT Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-m', 'Synthetic disposable project input')
        # B exercises a different independent external-governance parent.
        workspace = directory / ('external-governance-storage' if label == 'B' else 'governance')
        workspace.mkdir()
        (workspace / 'unrelated.txt').write_bytes(b'Unrelated existing workspace file; preserve exactly.\r\n')
        target = workspace / (label + '_ADAPT')
        params = dict(workspace=str(workspace), target=str(target), projectDirectory=str(project), document=str(document),
            projectName=name, projectType='Data Pipeline' if label == 'C' else 'API Service',
            deploymentMode=mode, routingMode=routing, date='2026-12-10', typeJustification='NONE')
        parameter_file = directory / 'parameters.json'
        dump(parameter_file, params)
        paths = {key: params[key] for key in ['workspace', 'target', 'projectDirectory', 'document']}
        readonly = directory / 'readonly-preview.json'
        dump(readonly, {'schemaVersion': 2, 'scaffoldBinding': paths})
        state_config = directory / 'readonly-state.json'
        dump(state_config, {'schemaVersion': 1, 'instanceRoot': str(target)})
        result[label] = dict(label=label, directory=directory, project=project, workspace=workspace, target=target,
                             params=params, paths=paths, parametersFile=parameter_file, readonly=readonly, stateConfig=state_config,
                             projectBefore=inventory(project), gitBefore=inventory(project / '.git'),
                             workspaceBefore=inventory(workspace))
    return result


def authorize(profile, suffix='reviewed'):
    """Full installed CLI preview and external synthetic operator authorization."""
    command = [str(Path(sys.executable).with_name('adapt-scaffold.exe')), 'preview', '--parameters', str(profile['parametersFile'])]
    result = subprocess.run(command, cwd=profile['directory'], capture_output=True, text=True, encoding='utf-8', timeout=60)
    if result.returncode:
        raise AssertionError(result.stderr)
    plan = json.loads(result.stdout)
    preview = profile['directory'] / ('full-cli-preview-' + suffix + '.json')
    assert not preview.exists(), 'Retain prior operator evidence'
    preview.write_text(result.stdout, encoding='utf-8')
    config = profile['directory'] / ('authorized-' + suffix + '.json')
    assert not config.exists()
    dump(config, {'schemaVersion': 3, 'scaffoldBinding': profile['paths'], 'creationAuthorization': {
        'operation': 'SCAFFOLD_CREATE', 'previewFile': str(preview), 'previewIdentity': plan['planSha256']}})
    profile.update(plan=plan, previewFile=preview, authorized=config)
    return plan
