"""Smoke tests for Speaker Labels: run the entrypoint the way BashCut does, with sample requests.

    python3 -m unittest discover -s tests -v

Build first when the plugin has a build.sh. These tests use only the Python standard library and are not shipped.
"""
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "plugin.json").read_text())
ENTRYPOINT = ROOT / MANIFEST["entrypoint"]


def environment(folder):
    """The filtered environment BashCut gives plugin processes."""
    data, cache = pathlib.Path(folder, "data"), pathlib.Path(folder, "cache")
    data.mkdir(exist_ok=True)
    cache.mkdir(exist_ok=True)
    env = {key: os.environ[key] for key in ("HOME", "TMPDIR", "LANG", "LC_ALL") if key in os.environ}
    env.update({
        "PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin"),
        "BASHCUT_PLUGIN_ID": MANIFEST["id"],
        "BASHCUT_PLUGIN_DIR": str(ROOT),
        "BASHCUT_PLUGIN_API_VERSION": str(MANIFEST["apiVersion"]),
        "BASHCUT_PLUGIN_DATA": str(data),
        "BASHCUT_PLUGIN_CACHE": str(cache),
        "SPEAKER_FAKE": os.environ.get("SPEAKER_FAKE_FOR_TEST", "1"),  # no model, no network
    })
    return env


def rpc(folder, method, params, provider=None):
    """One request over the one-shot transport (`provider rpc`)."""
    request = {"id": "r1", "apiVersion": MANIFEST["apiVersion"], "method": method, "params": params}
    if provider:
        request["provider"] = provider
    out = subprocess.run([str(ENTRYPOINT), "rpc"], input=json.dumps(request) + "\n", capture_output=True, text=True,
                         cwd=ROOT, env=environment(folder), timeout=60)
    if out.returncode != 0:
        raise AssertionError(f"exit {out.returncode}: {out.stderr}")
    response = json.loads(out.stdout)
    if response.get("id") != "r1":
        raise AssertionError(f"the response id does not match: {out.stdout}")
    return response


class Session:
    """The session transport (`provider session`): newline-delimited JSON in both directions."""

    def __init__(self, folder, features=()):
        """`features`: the host features BashCut lists in its hello (API 8), such as "views.colorPicker"."""
        self.process = subprocess.Popen([str(ENTRYPOINT), "session"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, cwd=ROOT, env=environment(folder))
        self.send({"type": "hello", "apiVersion": MANIFEST["apiVersion"], "host": "BashCut", "pluginId": MANIFEST["id"],
                   "features": list(features)})
        hello = self.read()
        if hello.get("type") != "hello":
            raise AssertionError(f"expected hello, got {hello}")

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def read(self):
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError(f"the session ended: {self.process.stderr.read()}")
        return json.loads(line)

    def request(self, request_id, method, params, provider=None, on_call=None):
        """Sends a request and returns (lines before the reply, reply). `on_call(call)` answers host calls."""
        request = {"type": "request", "id": request_id, "apiVersion": MANIFEST["apiVersion"], "method": method,
                   "params": params}
        if provider:
            request["provider"] = provider
        self.send(request)
        lines = []
        while True:
            message = self.read()
            if message.get("type") == "call" and on_call:
                self.send({"type": "callResult", "callId": message["callId"], **on_call(message)})
            if message.get("type") in ("progress", "event", "call"):
                lines.append(message)
                continue
            if message.get("id") != request_id:
                raise AssertionError(f"reply for another request: {message}")
            return lines, message

    def close(self):
        self.send({"type": "shutdown"})
        self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()
        self.process.stdin.close()


def call(folder, method, params, provider=None):
    """One request over the plugin's own transport; returns the response."""
    if MANIFEST.get("transport") != "session":
        return rpc(folder, method, params, provider)
    session = Session(folder)
    try:
        return session.request("r1", method, params, provider)[1]
    finally:
        session.close()


class ManifestTests(unittest.TestCase):
    def test_entrypoint_is_executable(self):
        self.assertTrue(os.access(ENTRYPOINT, os.X_OK), f"{ENTRYPOINT} is missing or not executable (build first?)")

    def test_unknown_method_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            response = call(folder, "nope.nothing", {})
        self.assertIn("error", response)


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.output = pathlib.Path(self.folder, "request")
        self.output.mkdir(mode=0o700)

    def run_capability(self, params, options=None):
        response = call(self.folder, "captions.transcribe",
                        {"mediaPath": "/tmp/missing.m4a", "language": "vi", "outputDirectory": str(self.output),
                         "options": options or {}, **params}, provider="bashcut.speaker-labels.transcribe")
        return response

    def test_words_carry_speaker_labels_in_order_of_appearance(self):
        result = self.run_capability({})["result"]
        words = json.loads(pathlib.Path(self.output, result["wordsPath"]).read_text(encoding="utf-8"))
        self.assertEqual([w["speaker"] for w in words],
                         ["Speaker 1"] * 4 + ["Speaker 2"] * 2 + ["Speaker 1"] * 3)
        self.assertEqual(words[0]["text"], "Xin")
        self.assertTrue(all(0 <= w["confidence"] <= 1 for w in words))

    def test_captions_end_where_the_speaker_changes(self):
        result = self.run_capability({})["result"]
        srt = pathlib.Path(self.output, result["srtPath"])
        self.assertTrue(srt.resolve().is_relative_to(self.output.resolve()))
        text = srt.read_text(encoding="utf-8")
        self.assertIn("00:00:00,500 --> 00:00:01,700\nXin chào các bạn.", text)
        self.assertIn("00:00:02,600 --> 00:00:03,200\nChào anh.", text)

    def test_the_time_range_keeps_only_words_inside_it(self):
        result = self.run_capability({"startSeconds": 2.5, "endSeconds": 3.5})["result"]
        words = json.loads(pathlib.Path(self.output, result["wordsPath"]).read_text(encoding="utf-8"))
        self.assertEqual([w["text"] for w in words], ["Chào", "anh.", "Hôm"])

    def test_nothing_in_range_is_an_error(self):
        response = self.run_capability({"startSeconds": 50, "endSeconds": 60})
        self.assertEqual(response["error"]["code"], "no_speech")

    def test_real_backend_needs_consent_before_any_download(self):
        os.environ["SPEAKER_FAKE_FOR_TEST"] = "0"
        try:
            refused = self.run_capability({}, {"huggingFaceToken": "hf_x"})
            self.assertEqual(refused["error"]["code"], "consent_required")
            self.assertIn("1.6 GB", refused["error"]["message"])
            no_token = self.run_capability({}, {"acceptDownloads": True})
            self.assertEqual(no_token["error"]["code"], "token_required")
        finally:
            del os.environ["SPEAKER_FAKE_FOR_TEST"]
        self.assertFalse(any(pathlib.Path(self.folder, "cache").iterdir()), "nothing may be downloaded or cached")


class LabelTests(unittest.TestCase):
    def setUp(self):
        import sys
        sys.path.insert(0, str(ROOT / "bin"))
        global speakers
        import speakers

    def test_a_word_across_two_turns_takes_the_larger_overlap(self):
        words = [{"text": "a", "start": 1.0, "end": 2.0}]
        turns = [{"start": 0, "end": 1.3, "speaker": "X"}, {"start": 1.3, "end": 3, "speaker": "Y"}]
        self.assertEqual(speakers.label_words(words, turns)[0]["speaker"], "Speaker 1")
        self.assertEqual(speakers.label_words(words, turns[::-1])[0]["speaker"], "Speaker 1")

    def test_a_word_in_a_gap_takes_a_near_turn_or_none(self):
        turns = [{"start": 0, "end": 1, "speaker": "X"}]
        near, far = {"text": "a", "start": 1.2, "end": 1.4}, {"text": "b", "start": 5, "end": 5.2}
        labelled = speakers.label_words([near, far], turns)
        self.assertEqual(labelled[0]["speaker"], "Speaker 1")
        self.assertNotIn("speaker", labelled[1])


if __name__ == "__main__":
    unittest.main()
