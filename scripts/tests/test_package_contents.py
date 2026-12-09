"""What package.py puts in an archive: tests, listing and build inputs stay out, the plugin's own code ships.

Online Resources 0.0.4–0.0.6 shipped without src/ (bashcut-plugins#98): src/ was left out of every plugin, but a
plugin without a build.sh runs its code from there. The last test packages the real plugin and runs the archive."""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("package", SCRIPTS / "package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


def touch(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def staged_files(folder):
    """The files package.py would put in the archive, relative to the plugin folder."""
    target = pathlib.Path(tempfile.mkdtemp()) / "staged"
    try:
        shutil.copytree(folder, target, ignore=package.unshipped(folder))
        return {str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()}
    finally:
        shutil.rmtree(target.parent, ignore_errors=True)


class UnshippedTests(unittest.TestCase):
    def setUp(self):
        self.folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        for name in ["plugin.json", "listing.json", "versions.json", "bin/provider", "tests/test_plugin.py",
                     "src/main.py", "lib/tests/fixture.json", "lib/src/helper.py", "bin/__pycache__/x.pyc",
                     ".DS_Store", "lib/.DS_Store"]:
            touch(self.folder / name)

    def test_without_build_sh_src_ships(self):
        self.assertEqual(staged_files(self.folder), {
            "plugin.json", "bin/provider", "src/main.py", "lib/tests/fixture.json", "lib/src/helper.py"})

    def test_with_build_sh_the_build_inputs_stay_out(self):
        for name in ["build.sh", "package.json", "package-lock.json", "tsconfig.json", "node_modules/a/index.js",
                     "dist/plugin.mjs"]:
            touch(self.folder / name)
        self.assertEqual(staged_files(self.folder), {
            "plugin.json", "bin/provider", "lib/tests/fixture.json", "lib/src/helper.py", "dist/plugin.mjs"})

    def test_a_package_json_without_build_sh_ships(self):
        touch(self.folder / "package.json", "{}")
        self.assertIn("package.json", staged_files(self.folder))


class ResourcesArchiveTests(unittest.TestCase):
    """Packages plugins/resources as the release does (unsigned) and runs bin/provider from the unzipped archive."""

    def test_packaged_resources_runs(self):
        work = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        env = {k: v for k, v in os.environ.items() if k != "BASHCUT_SIGNING_KEY"}
        # manifest_for reads ROOT/plugins, so read the real plugin before pointing ROOT (dist/) at the temp folder.
        folder, manifest, _ = package.manifest_for("resources")
        with mock.patch.object(package, "ROOT", work), mock.patch.dict(os.environ, env, clear=True):
            archive, _, signature = package.package("resources", folder, manifest)
        self.assertIsNone(signature)
        listing = subprocess.run(["unzip", "-Z1", str(archive)], capture_output=True, text=True, check=True)
        names = set(listing.stdout.split())
        plugin = manifest["id"]
        for path in ["bin/provider", "bin/bridge/bashcut", "src/main.py", "src/bridge.py", "src/resources.py",
                     "src/bashcut_plugin.py", "plugin.json"]:
            self.assertIn(f"{plugin}/{path}", names)
        self.assertFalse([n for n in names if n.startswith(f"{plugin}/tests/")])
        self.assertNotIn(f"{plugin}/listing.json", names)

        unzipped = work / "unzipped"
        subprocess.run(["ditto", "-x", "-k", str(archive), str(unzipped)], check=True)
        provider = unzipped / plugin / "bin" / "provider"
        out = subprocess.run([str(provider), "session"], input="\n".join(json.dumps(m) for m in [
            {"type": "hello", "apiVersion": 11, "features": []},
            {"type": "request", "id": "r1", "apiVersion": 11, "method": "plugin.action",
             "params": {"action": "bashcut.resources.fetch", "params": {"script": "logos", "args": "--help"}}},
            {"type": "shutdown"}]) + "\n", capture_output=True, text=True, timeout=60,
            env={**env, "BASHCUT_PLUGIN_DATA": str(work / "data"), "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = [json.loads(line) for line in out.stdout.splitlines() if line.strip()]
        self.assertEqual(lines[0]["type"], "hello")
        self.assertIn("--brands", lines[-1]["result"]["data"]["output"])


if __name__ == "__main__":
    unittest.main()
