"""Package the exact shared reader and its read-only operation guard."""

from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithSharedReader(build_py):
    shared = ("state_reader.py", "operation_guard.py")

    def run(self):
        super().run()
        for name in self.shared:
            source = Path(__file__).parent / "ADAPT/TOOLS/supporting_modules" / name
            self.copy_file(str(source), str(Path(self.build_lib) / "adapt_mcp" / name))

    def get_source_files(self):
        return super().get_source_files() + ["ADAPT/TOOLS/supporting_modules/" + name for name in self.shared]


setup(cmdclass={"build_py": BuildWithSharedReader})
