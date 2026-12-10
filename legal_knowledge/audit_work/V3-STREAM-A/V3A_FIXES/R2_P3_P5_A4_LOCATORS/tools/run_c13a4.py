"""Run a C13-A4 tool on Windows without symlink privilege: symlink_to copies the (hash-verified) target instead."""
import pathlib, runpy, shutil, sys
def _copy(self, target, target_is_directory=False):
    shutil.copyfile(target, self)
pathlib.Path.symlink_to = _copy
_res = pathlib.Path.resolve
tool = sys.argv[1]; sys.argv = sys.argv[1:]
sys.path.insert(0, str(pathlib.Path(tool).parent))
runpy.run_path(tool, run_name="__main__")
