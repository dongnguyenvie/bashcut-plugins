"""scripts/test-archive.sh checks the files plugin.json runs are in the packaged archive (#99)."""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "test-archive.sh"


class TestArchiveTests(unittest.TestCase):
    def setUp(self):
        self.work = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)

    def archive(self, files):
        folder = self.work / "stage" / "example.no-such-plugin"
        folder.mkdir(parents=True)
        manifest = {"id": "example.no-such-plugin", "entrypoint": "bin/provider",
                    "dependencies": [{"id": "tool", "probe": {"executable": "bin/check"},
                                      "install": {"command": {"executable": "bin/setup"}}}]}
        (folder / "plugin.json").write_text(json.dumps(manifest))
        for name, executable in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/sh\n")
            path.chmod(0o755 if executable else 0o644)
        archive = self.work / "example.zip"
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(folder), str(archive)], check=True)
        return subprocess.run([str(SCRIPT), "no-such-plugin", str(archive)], capture_output=True, text=True)

    def test_a_complete_archive_passes(self):
        result = self.archive({"bin/provider": True, "bin/check": True, "bin/setup": True})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_missing_or_non_executable_file_fails(self):
        result = self.archive({"bin/provider": True, "bin/check": False})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("bin/check is not executable", result.stdout)
        self.assertIn("bin/setup is not in the archive", result.stdout)


if __name__ == "__main__":
    unittest.main()
