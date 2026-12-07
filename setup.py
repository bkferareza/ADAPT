"""Package the exact sole reader source; never maintain a second parser copy."""

from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithSharedReader(build_py):
    def run(self):
        super().run()
        source = Path(__file__).parent / "ADAPT/TOOLS/supporting_modules/state_reader.py"
        self.copy_file(str(source), str(Path(self.build_lib) / "adapt_mcp/state_reader.py"))

    def get_source_files(self):
        return super().get_source_files() + ["ADAPT/TOOLS/supporting_modules/state_reader.py"]


setup(cmdclass={"build_py": BuildWithSharedReader})
