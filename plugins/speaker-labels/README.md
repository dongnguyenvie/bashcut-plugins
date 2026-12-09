# Speaker Labels

A `captions.transcribe` provider that also says who spoke: it transcribes with WhisperX (Whisper large-v3 turbo, word
alignment) and finds speakers with pyannote, then fills each word's `speaker` (`Speaker 1`, `Speaker 2`… in order of
first appearance) in the words file. BashCut keeps the labels in the media's source transcript (`media transcript`).
Captions end where the speaker changes. Everything runs on this Mac; companion to BashCut issue 785 (reframe to the
active speaker).

## Models and consent

The install recipe (`bin/setup`) installs only the pinned Python packages. The models (about 2 GB: Whisper, a
word-timing model, the gated pyannote model) download **the first time a transcription runs**, and only after the user
turns on **Allow model downloads** and enters a Hugging Face token in the plugin's options (the consent text is in the
option's help and in the `consent_required` error). Nothing is downloaded or cached before that.

## Files

- `bin/handlers.py`: the `captions.transcribe` handler: consent, backend choice, output files
- `bin/speakers.py`: `label_words` (word to speaker by overlap), caption cues, `FakeBackend`, `WhisperXBackend`
- `bin/bashcut_plugin.py`: the protocol; `bin/provider`, `bin/check`, `bin/setup`, `bin/install-uv`: launcher, probe, recipe
- `skills/speaker-labels`: how agents use it
- `tests/test_plugin.py`: runs the entrypoint with `SPEAKER_FAKE=1` (fixed words and turns: no ML, no network)

## Test

```sh
python3 -m unittest discover -s plugins/speaker-labels/tests -v
```
