"""Package the exact shared reader and its read-only operation guard."""

from pathlib import Path
import hashlib
import json
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithSharedReader(build_py):
    shared = ("state_reader.py", "operation_guard.py")

    def run(self):
        super().run()
        for name in self.shared:
            source = Path(__file__).parent / "ADAPT/TOOLS/supporting_modules" / name
            self.copy_file(str(source), str(Path(self.build_lib) / "adapt_mcp" / name))
        self.copy_file(str(Path(__file__).parent / 'ADAPT/MCP/SCAFFOLD_CLI.md'),
                       str(Path(self.build_lib) / 'adapt_mcp/distribution/SCAFFOLD_CLI.md'))
        self.copy_file(str(Path(__file__).parent / 'ADAPT/MCP/MCP_PREPARATION.md'),
                       str(Path(self.build_lib) / 'adapt_mcp/distribution/MCP_PREPARATION.md'))
        self.copy_file(str(Path(__file__).parent / 'ADAPT/MCP/MCP_CREATION.md'),
                       str(Path(self.build_lib) / 'adapt_mcp/distribution/MCP_CREATION.md'))
        self.copy_file(str(Path(__file__).parent / 'ADAPT/MCP/MULTI_INSTANCE.md'),
                       str(Path(self.build_lib) / 'adapt_mcp/distribution/MULTI_INSTANCE.md'))
        for document in ('INSTALLATION.md', 'RELEASE_NOTES_0.3.0.md', 'SHARED_FRAMEWORK_RESOURCES.md', 'SHARED_DETERMINISTIC_TOOLS.md', 'SHARED_CONTRACT_RESOLUTION.md', 'RESOURCE_ARRANGEMENTS.md'):
            self.copy_file(str(Path(__file__).parent / 'ADAPT/MCP' / document),
                           str(Path(self.build_lib) / 'adapt_mcp/distribution' / document))
        framework = Path(__file__).parent / 'ADAPT'
        output = Path(self.build_lib) / 'adapt_mcp/scaffold_data'
        files = self.scaffold_sources(framework)
        identities = {}
        for reference in files:
            source = framework / reference
            if source.is_symlink() or not source.is_file():
                raise ValueError('Missing canonical scaffold resource: ' + reference)
            destination = output / reference
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            identities[reference] = hashlib.sha256(source.read_bytes()).hexdigest()
        (output / 'RESOURCE_MANIFEST.json').write_text(json.dumps({
            'frameworkVersion': 'ADAPT-FW-0011',
            'frameworkCommit': 'e60a08d90b08c6cf232339391c4069a23c91513e',
            'files': identities}, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        candidate = framework / 'FRAMEWORK_RELEASES/FW0012'
        candidate_manifest = json.loads((candidate / 'RESOURCE_MANIFEST.json').read_text('utf-8'))
        candidate_output = Path(self.build_lib) / 'adapt_mcp/fw0012_data'
        for reference, expected in candidate_manifest['files'].items():
            source = candidate / reference if (candidate / reference).is_file() else framework / reference
            if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                raise ValueError('FW-0012 resource identity mismatch: ' + reference)
            destination = candidate_output / reference
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
        (candidate_output / 'RESOURCE_MANIFEST.json').write_bytes((candidate / 'RESOURCE_MANIFEST.json').read_bytes())

    @staticmethod
    def scaffold_sources(framework):
        manifest = json.loads((framework / 'TOOLS/MANIFEST.json').read_text(encoding='utf-8'))
        return sorted({
            *('CANONICAL_STARTERS/' + p.relative_to(framework / 'CANONICAL_STARTERS').as_posix()
              for p in (framework / 'CANONICAL_STARTERS').rglob('*') if p.is_file()),
            *('TOOLS/' + name for name in manifest['files']),
            *manifest['instance_files'], 'TOOLS/MANIFEST.json',
            'VALIDATION/distribute_tools.py', 'FRAMEWORK_LEARNING_REGISTER.md',
            'START_HERE.md', 'SCAFFOLD_WORKFLOW_AGENT.md', 'SCAFFOLD_OUTPUT_CONTRACT.md',
            'DEPLOYMENT_MODES.md', 'WORKCELL_ONBOARDING_CONTRACT.md'})

    def get_source_files(self):
        return (super().get_source_files() + ["ADAPT/TOOLS/supporting_modules/" + name for name in self.shared]
                + ['ADAPT/' + name for name in self.scaffold_sources(Path(__file__).parent / 'ADAPT')])


setup(cmdclass={"build_py": BuildWithSharedReader})
