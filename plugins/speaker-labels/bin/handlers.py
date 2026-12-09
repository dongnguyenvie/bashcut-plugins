"""Speaker Labels: provides captions.transcribe (provider bashcut.speaker-labels.transcribe).

It transcribes with word times like any transcriber and also fills each word's `speaker` (`Speaker 1`, `Speaker 2`…)
in the words file, so BashCut keeps the labels in the media's source transcript. Params and result rules:
https://github.com/dongnguyenvie/BashCut/blob/main/docs/guides/plugins.md#captions-transcribe
"""
import json
import os

from bashcut_plugin import PluginError
import speakers


def backend_for(options, environment=os.environ):
    """The fake backend under SPEAKER_FAKE=1, otherwise WhisperX, which needs the user's consent and a token."""
    if environment.get("SPEAKER_FAKE") == "1":
        return speakers.FakeBackend()
    if options.get("acceptDownloads") is not True:
        raise PluginError("consent_required", speakers.CONSENT_TEXT)
    token = (options.get("huggingFaceToken") or "").strip()
    if not token:
        raise PluginError("token_required", "Enter your Hugging Face token in this plugin's options. " + speakers.CONSENT_TEXT)
    cache = environment.get("BASHCUT_PLUGIN_CACHE") or os.path.expanduser(
        "~/Library/Caches/BashCut/PluginData/bashcut.speaker-labels")
    os.makedirs(cache, exist_ok=True)
    os.environ["HF_HOME"] = os.path.join(cache, "huggingface")
    try:
        return speakers.WhisperXBackend(cache, token)
    except ImportError as error:
        raise PluginError("dependency_missing", "Install the plugin's dependencies in Plugins first") from error


def transcribe(params, host, environment=os.environ):
    options = params.get("options") or {}
    start, end = params.get("startSeconds"), params.get("endSeconds")
    backend = backend_for(options, environment)
    media = params["mediaPath"]
    if environment.get("SPEAKER_FAKE") != "1" and not os.path.isfile(media):
        raise PluginError("media_missing", f"Cannot open media: {media}")
    host.progress(0.05, "Starting")
    words = backend.words(media, params.get("language"), start, end, host.progress)
    turns = backend.turns(media, start, end, int(options.get("minSpeakers") or 0), int(options.get("maxSpeakers") or 0),
                          host.progress)
    words = speakers.clip_to_range(speakers.label_words(words, turns), start, end)
    if not words:
        raise PluginError("no_speech", "No speech was found in this media")
    folder = params["outputDirectory"]
    srt = os.path.join(folder, "captions.srt")
    with open(srt, "w", encoding="utf-8") as out:
        out.write(speakers.subrip(speakers.cues(words, int(options.get("maxCharacters") or 42))))
    words_path = os.path.join(folder, "words.json")
    with open(words_path, "w", encoding="utf-8") as out:
        json.dump([{key: value for key, value in {
            "text": w["text"], "start": round(w["start"], 3), "end": round(w["end"], 3),
            "confidence": w.get("confidence"), "speaker": w.get("speaker")}.items() if value is not None}
            for w in words], out, ensure_ascii=False)
    host.progress(1.0, "Done")
    return {"srtPath": srt, "wordsPath": words_path}


def handle(method, params, host):
    if method != "captions.transcribe":
        raise PluginError("unknown_method", f"Speaker Labels does not handle {method}")
    return transcribe(params, host)
