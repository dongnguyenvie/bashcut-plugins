---
name: speaker-labels
description: Transcribe with speaker labels using the local Speaker Labels plugin, so each transcript word says who spoke. Use when the user wants to know who said what, to caption an interview or podcast by speaker, or to prepare speaker-based edits. Triggers: "ai nói", "người nói", "phân biệt giọng", "speaker", "diarization", "who is speaking".
---

# Speaker labels

Speaker Labels provides `captions.transcribe` on this Mac (WhisperX: Whisper large-v3 turbo, word alignment and the
pyannote speaker model). Each word in the media's transcript carries `speaker` (`Speaker 1`, `Speaker 2`… in order of
first appearance). Labels are not names: ask the user who is who.

## Before transcribing

1. The user must install it (Plugins › Install Dependencies…), turn on **Allow model downloads** and enter a Hugging
   Face token in the plugin's options. Only they can do that: the options are theirs alone and cannot be set by an
   agent. Without them the request fails with `consent_required` or `token_required`; tell the user, do not retry.
2. The pyannote model is gated: the token's account must accept its terms on huggingface.co first.
3. When the number of speakers is known, set `minSpeakers` and `maxSpeakers` (for example both 2) in the options.

## Transcribe

1. `bashcut media list`, then `bashcut media transcribe --media <id> --provider bashcut.speaker-labels.transcribe`
   (a job: poll `bashcut jobs status`). The first run downloads the models and takes long.
2. `bashcut media transcript --media <id> --as words` shows each word with its `speaker`.
3. `bashcut captions generate --media <id> --provider bashcut.speaker-labels.transcribe` makes captions that end where
   the speaker changes.

## Check

- Count the speakers in the transcript against what the user expects; a third label for a few words is usually the
  same person. Re-run with `minSpeakers`/`maxSpeakers` set.
- Words with no `speaker` fell in silence or crosstalk the model gave to nobody.
