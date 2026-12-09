"""Speaker labelling: backends (a fake one for tests, WhisperX for real) and the pure logic that gives each word a
speaker. A backend answers two questions about a stretch of media: which words were said (`words`) and who spoke
when (`turns`); `label_words` joins them. Nothing here imports a model library except `WhisperXBackend`, and only
when it runs."""
import os

SAMPLE_RATE = 16000
# The models downloaded on first use (see CONSENT_TEXT). Bump revisions on purpose, in a plugin release.
WHISPER_MODEL = "large-v3-turbo"
DIARIZATION_MODEL = "pyannote/speaker-diarization-community-1"

CONSENT_TEXT = (
    "Speaker Labels downloads its models the first time it runs: Whisper large-v3 turbo (about 1.6 GB), a word-timing "
    "model for the language (about 0.4 GB) and the pyannote speaker model (about 0.1 GB, MIT, gated on Hugging Face: "
    "accept its terms at huggingface.co/" + DIARIZATION_MODEL + " with the account your token belongs to). "
    "Nothing is downloaded until you turn on 'Allow model downloads' in this plugin's options. Your audio never leaves "
    "this Mac; only the model files and your Hugging Face token go to huggingface.co.")


class Cancelled(Exception):
    pass


def label_words(words, turns, tolerance=0.5):
    """Gives each word the speaker whose turn overlaps it most; a word in a gap takes the nearest turn within
    `tolerance` seconds, otherwise it has no speaker. Labels are renamed `Speaker 1`, `Speaker 2`… in order of first
    appearance, whatever the model called them. Returns new word dicts; the input is not changed."""
    names = {}
    labelled = []
    for word in words:
        start, end = float(word["start"]), float(word["end"])
        best, best_overlap, nearest, nearest_gap = None, 0.0, None, tolerance
        for turn in turns:
            overlap = min(end, turn["end"]) - max(start, turn["start"])
            if overlap > best_overlap:
                best, best_overlap = turn["speaker"], overlap
            gap = max(turn["start"] - end, start - turn["end"], 0.0)
            if gap <= nearest_gap and overlap <= 0:
                nearest, nearest_gap = turn["speaker"], gap
        raw = best if best is not None else nearest
        item = dict(word)
        if raw is not None:
            item["speaker"] = names.setdefault(raw, f"Speaker {len(names) + 1}")
        labelled.append(item)
    return labelled


def clip_to_range(words, start, end):
    """The words inside [start, end] (a missing bound is open)."""
    return [w for w in words
            if (start is None or w["end"] > start) and (end is None or w["start"] < end)]


def cues(words, max_characters=42, max_seconds=6.0, gap_seconds=1.0):
    """Groups words into subtitle cues: a cue ends at a speaker change, a pause, a sentence end or a full line."""
    result, current = [], []

    def flush():
        if current:
            result.append({"start": current[0]["start"], "end": current[-1]["end"],
                           "text": " ".join(w["text"] for w in current)})
            current.clear()

    for word in words:
        if current:
            text = " ".join(w["text"] for w in current) + " " + word["text"]
            if (word.get("speaker") != current[-1].get("speaker")
                    or word["start"] - current[-1]["end"] > gap_seconds
                    or len(text) > max_characters
                    or word["end"] - current[0]["start"] > max_seconds
                    or current[-1]["text"].endswith((".", "?", "!", "…"))):
                flush()
        current.append(word)
    flush()
    return result


def timestamp(seconds):
    millis = int(round(max(seconds, 0.0) * 1000))
    return f"{millis // 3600000:02}:{millis // 60000 % 60:02}:{millis // 1000 % 60:02},{millis % 1000:03}"


def subrip(cue_list):
    return "".join(f"{i}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['text']}\n\n"
                   for i, c in enumerate(cue_list, 1))


class FakeBackend:
    """Fixed words and two speakers, with no model and no network (SPEAKER_FAKE=1; tests and CI)."""

    TEXT = [("Xin", 0.5, 0.8), ("chào", 0.8, 1.1), ("các", 1.1, 1.3), ("bạn.", 1.3, 1.7),
            ("Chào", 2.6, 2.9), ("anh.", 2.9, 3.2), ("Hôm", 3.4, 3.6), ("nay", 3.6, 3.8), ("vui", 3.8, 4.1)]
    TURNS = [{"start": 0.4, "end": 1.9, "speaker": "SPEAKER_01"},
             {"start": 2.5, "end": 3.3, "speaker": "SPEAKER_00"},
             {"start": 3.3, "end": 4.2, "speaker": "SPEAKER_01"}]

    def words(self, media, language, start, end, progress):
        progress(0.5, "Transcribing (fake)")
        return [{"text": t, "start": s, "end": e, "confidence": 0.9} for t, s, e in self.TEXT]

    def turns(self, media, start, end, min_speakers, max_speakers, progress):
        progress(0.9, "Finding speakers (fake)")
        return [dict(t) for t in self.TURNS]


class WhisperXBackend:
    """WhisperX (faster-whisper + wav2vec2 alignment + pyannote) on the CPU. Models are downloaded into the plugin's
    cache the first time they are needed; the caller has checked the user's consent."""

    def __init__(self, cache, token):
        self.cache, self.token = cache, token
        self._audio = {}

    def audio(self, media, start, end):
        import whisperx
        key = (media, start, end)
        if key not in self._audio:
            samples = whisperx.load_audio(media)
            begin = int((start or 0) * SAMPLE_RATE)
            self._audio = {key: samples[begin:int(end * SAMPLE_RATE) if end else None]}
        return self._audio[key]

    def words(self, media, language, start, end, progress):
        import whisperx
        audio = self.audio(media, start, end)
        progress(0.1, "Loading the Whisper model (downloads on first use)")
        model = whisperx.load_model(WHISPER_MODEL, "cpu", compute_type="int8", language=language or None,
                                    download_root=os.path.join(self.cache, "whisper"))
        progress(0.2, "Transcribing")
        result = model.transcribe(audio, batch_size=8, language=language or None)
        progress(0.5, "Aligning words")
        aligner, metadata = whisperx.load_align_model(language_code=result["language"], device="cpu")
        aligned = whisperx.align(result["segments"], aligner, metadata, audio, "cpu")
        offset = start or 0.0
        return [{"text": w["word"], "start": w["start"] + offset, "end": w["end"] + offset,
                 "confidence": w.get("score")}
                for w in aligned["word_segments"] if "start" in w and "end" in w]

    def turns(self, media, start, end, min_speakers, max_speakers, progress):
        from whisperx.diarize import DiarizationPipeline
        audio = self.audio(media, start, end)
        progress(0.7, "Loading the speaker model (downloads on first use)")
        pipeline = DiarizationPipeline(model_name=DIARIZATION_MODEL, use_auth_token=self.token, device="cpu")
        progress(0.75, "Finding speakers")
        table = pipeline(audio, min_speakers=min_speakers or None, max_speakers=max_speakers or None)
        offset = start or 0.0
        return [{"start": float(row.start) + offset, "end": float(row.end) + offset, "speaker": str(row.speaker)}
                for row in table.itertuples()]
