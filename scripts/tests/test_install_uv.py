"""The Python plugins' install recipes download a pinned, checksummed uv and install pinned packages (#100)."""
import os
import pathlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SOURCE = ROOT / "scripts" / "shared" / "install-uv"
SETUPS = sorted(path for path in (ROOT / "plugins").glob("*/bin/setup") if "uv" in path.read_text())


class InstallUvTests(unittest.TestCase):
    def test_the_python_recipes_are_found(self):
        self.assertEqual({path.parent.parent.name for path in SETUPS},
                         {"whisper-captions", "vieneu-tts", "resources", "speaker-labels"})

    def test_every_copy_matches_the_shared_source(self):
        for setup in SETUPS:
            copy = setup.parent / "install-uv"
            with self.subTest(plugin=setup.parent.parent.name):
                self.assertTrue(copy.is_file(), f"{copy} is missing: copy scripts/shared/install-uv")
                self.assertEqual(copy.read_bytes(), SOURCE.read_bytes(),
                                 f"{copy} differs from scripts/shared/install-uv")
                self.assertTrue(os.access(copy, os.X_OK))
                self.assertIn('"$here/install-uv"', setup.read_text())

    def test_the_version_and_sums_are_pinned(self):
        text = SOURCE.read_text()
        self.assertRegex(text, r"\nUV_VERSION=\d+\.\d+\.\d+\n")
        self.assertRegex(text, r"\nUV_SHA256_AARCH64=[0-9a-f]{64}\n")
        self.assertRegex(text, r"\nUV_SHA256_X86_64=[0-9a-f]{64}\n")

    def test_nothing_downloads_from_a_moving_release(self):
        for path in (ROOT / "plugins").rglob("*"):
            if path.is_file() and "node_modules" not in path.parts and path.suffix not in {".zip", ".png", ".jpg"}:
                with self.subTest(path=str(path.relative_to(ROOT))):
                    self.assertNotIn("releases/latest", path.read_text(errors="ignore"))

    def test_packages_are_exact_versions_from_a_fixed_date(self):
        for setup in SETUPS:
            text = setup.read_text().replace("\\\n", " ")
            installs = [line for line in text.splitlines() if re.search(r'"\$uv" pip install', line)]
            with self.subTest(plugin=setup.parent.parent.name):
                self.assertTrue(installs)
                self.assertRegex(text, r"\nPACKAGES_DATE=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\n")
                for line in installs:
                    self.assertIn('--exclude-newer "$PACKAGES_DATE"', line)
                    requirements = re.findall(r'"([A-Za-z0-9_.-]+[=<>!~][^"]*)"', line)
                    self.assertTrue(requirements, line)
                    for requirement in requirements:
                        self.assertRegex(requirement, r"^[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.]*$")

    def test_a_tarball_with_the_wrong_sum_is_refused_before_it_runs(self):
        work = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        version = re.search(r"\nUV_VERSION=(\S+)\n", SOURCE.read_text()).group(1)
        marker = work / "ran"
        for target in ("aarch64-apple-darwin", "x86_64-apple-darwin"):
            folder = work / "stage" / f"uv-{target}"
            folder.mkdir(parents=True)
            fake = folder / "uv"
            fake.write_text(f"#!/bin/sh\ntouch '{marker}'\necho 'uv {version}'\n")
            fake.chmod(0o755)
            (work / "mirror" / version).mkdir(parents=True, exist_ok=True)
            with tarfile.open(work / "mirror" / version / f"uv-{target}.tar.gz", "w:gz") as archive:
                archive.add(folder, arcname=f"uv-{target}")
        result = subprocess.run([str(SOURCE), str(work / "bin")], capture_output=True, text=True,
                                env={**os.environ, "BASHCUT_UV_MIRROR": (work / "mirror").as_uri()})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Checksum mismatch", result.stderr)
        self.assertFalse((work / "bin" / "uv").exists())
        self.assertEqual(list((work / "bin").glob(".uv.*")), [], "the mktemp folder is removed on a failed install")
        self.assertFalse(marker.exists())
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
