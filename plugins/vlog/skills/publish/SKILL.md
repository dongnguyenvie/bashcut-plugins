---
name: publish
description: Finish a reviewed vlog for posting: platform facts, one export per output, cover candidates checked at phone size, YouTube chapters, post title, caption and hashtags. Use when the edit passed review and the user wants to post or export. Triggers: "xuất video", "đăng TikTok", "đăng Reels", "đăng YouTube", "hashtag", "ảnh bìa", "chương YouTube".
---

# Publish

Reply in the user's language. The project lists what it is made for in `output.presets` (`bashcut project get`); the
first one is the primary platform. Platform facts are **data with a source and a date**, not numbers to remember:
read them for every output, and when a fact is missing from the data, say so instead of filling it in (T17 §4).

## 1. Read the platform facts

`bashcut platforms get <id>` for each output (`tiktok`, `reels`, `shorts`, `youtube`; `bashcut platforms get --facts`
for all at once). Every field is `{value, kind hard|recommended|info, source, checked, confidence}`:

| Fact | Use it for |
|---|---|
| `maxSeconds` | the hard length limit; the only length rule |
| `shape`, `safeArea.*` | the frame and where the app's interface covers it (review already checks them) |
| `targetLUFS`, `maxTruePeakDbTP` | the export's loudness target (`--normalize-audio` uses it) |
| `bitrateMbps` | the platform's recompression line; vertical presets already export under it |
| `title.maxChars`, `title.visibleChars` | the hard title cap and how much shows before it is cut (where the data has them) |
| `cover.aspect` | the cover or thumbnail shape `export cover` writes |
| `chapters` | the chapter rule `export chapters` checks |
| `disclosure` | the platform's rule for AI-made or altered content (its upload toggle) |

A `hard` fact is a limit; a `recommended` one is a sourced default you may leave with a reason; `info` is context.
Quote the source when you tell the user a limit.

## 2. Before exporting

The review must pass with the measured picture and loudness (`bc:edit-workflow`, "Review before export"): no error.
Loudness is measured from a normalized export, so the last draft is exported with `--normalize-audio`. Request the
draft gate: `bashcut checkpoint request G5 --summary "<length, outputs, what was left on purpose>"`, poll `bashcut
checkpoint status`.

**Length**: the moment sets it; `maxSeconds` caps it. **Never trim to a "sweet spot"**: published sweet spots
contradict each other (Shorts 30–45 s in one source, "avoid 30–45 s" in another; TikTok 21–34 s or 15–30 s; T17 §3).
Mention one only as context when the user asks, with its source.

## 3. One export per output

Captions per output: `output.captions` maps a preset to `{mode burn|sidecar|both|none, format srt|vtt, track}`. Set it
when the outputs need different handling (vertical apps usually burned in; YouTube landscape often a sidecar file the
viewer can switch off, T09 §7), with one `setProjectProperties` edit (`bashcut timeline apply`), then export:

```sh
bashcut export start --preset reels --name market-vlog-reels --normalize-audio
bashcut export status
```

- Outputs of the **same shape** (Reels, TikTok, Shorts): one export each with its preset; the picture is the same,
  only the name, the target and the bit rate change. Check the edit fits the strictest output first: review checks
  every output's safe zones and `maxSeconds`.
- Another **shape** (a YouTube 16:9 version of a vertical edit, a 4:5 feed version) or a **shorter** cut: a separate
  edit. Save, copy the project folder (`<name>-youtube`), open the copy, `bashcut project format --canvas landscape
  --base-rev N`, set its `output.presets`, reframe and re-place text, review again, export. Never squeeze one edit into
  both shapes (T17 §4).
- `--bitrate` only for a measured reason; `export status` reports the bit rate written and the delivered file's
  checks.
- **A version without the music** (`--without music`): the same cut with voice and sound effects only, from the same
  timeline, so the creator can add the platform's own sound (a trending track on TikTok or Reels). Offer it when an
  output is TikTok, Reels or Shorts and the edit has a music bed; name it `<name>-nomusic`. When the cut was timed to
  the beat, say that a new track will not match the cuts. Its loudness is not checked by review (it is not the
  edit's mix): normalize it with `--normalize-audio` too.

## 4. Cover

1. Pick 2–3 candidate frames from real frames: `bashcut timeline sheet` (or `--text` to see frames with text), the
   hook's subject large, the hook text readable, no fake interface (T17 §4).
2. Write each candidate at the outputs' cover aspects: `bashcut export cover <frame>` (each output's `cover.aspect`,
   else its shape); `--aspect 16:9,9:16` to choose.
3. **Look at phone size**: `bashcut export cover <frame> --size 320` and read the PNGs. A cover is chosen at about
   320 px wide in a grid: the text must still read and be at least about 1/8 of the frame's height; 3–5 big words,
   fewer is often better (T17 §3: guizang tests at 320 px; ≤3 words in another source).
4. Report the chosen frame number and time, and the files in `render/`. The user sets the cover in the app they post
   to; YouTube takes the 16:9 still as a custom thumbnail.

## 5. Chapters (YouTube)

`bashcut export chapters --platform youtube` lists chapters from the section markers and checks each rule of the
platform's `chapters` fact (first at 00:00, the least count, the shortest chapter). Fix a failing rule in the edit's
markers (rename, merge a short section), not in the text. `--write` saves `render/chapters-youtube.txt` for the
description.

## 6. Title, caption and hashtags

Write them in the video's language. Hard caps come from the data; style is a sourced range you choose inside. The caps
below come from `platforms get` once core's platform data carries them (fields `caption.maxChars`, `hashtags.max`,
`description.maxChars`, `hashtags.ignoredAbove`); until a field is there, use the number in the table.

| Item | From the data | Sample range (style) | Why it varies |
|---|---|---|---|
| YouTube / Shorts title | `title.maxChars` (hard, 100), `title.visibleChars` | the number or question of the hook in the visible part; about 40 characters show on mobile, 60 on desktop (T17 §3) | the device most viewers use |
| TikTok / Reels caption | `caption.maxChars` (hard): TikTok 2200 (Content Posting API), Reels 2200 | the hook line, one detail, a question or CTA; front-load it, the feed shows only the first line or two | where the "more" cut falls in each app |
| Hashtags | `hashtags.max` (hard): Reels 5 (Instagram, Dec 2025), TikTok no official cap; `hashtags.ignoredAbove`: YouTube/Shorts ignores all of them past 60 | TikTok 3–5, Reels 3–5 (earlier vlog practice 3–8, T17 §3, now capped at 5); YouTube tags 5–12 (T17 §3) | topic, place, format; a niche needs fewer, broader ones |
| YouTube description | `description.maxChars` (hard, 5000) | the sections with chapter times from `export chapters`; sources and credits only when the user asks | — |

- Only claims with a source: prices, addresses, names and numbers the video shows or the brief sources (T01 §7). Never
  invent facts.
- Disclosure: never burn an AI, stock or "minh hoạ" label into the video; it makes it feel unnatural. When
  generated shots or voices are placed, read the platform's `disclosure` fact and tell the user in the summary to
  switch on the platform's own AI label at upload. A sponsored video says so in the first seconds with
  `vlog-disclosure`, in the user's wording.
- Credits: none on the video or in the post by default. Only when the user asks, list licensed music and stock in
  the description (`project credits`), never on the picture.

Report: per output the file, length, bit rate and loudness from `export status`; the cover files and frame; the
chapter list and any rule it fails; the title, caption and hashtags per platform; and which facts came from data
(with their `checked` date) and which are ranges you chose.

## 7. Batch publish step

For several finished projects, run the **Vlog publish batch** preset instead of repeating sections 3 and 5 by hand.
Save it once: `bashcut batch presets <this plugin's folder>/presets/publish-batch.json`, then
`bashcut batch run --preset "Vlog publish batch" --inputs <project1>,<project2>,…` (the user approves the batch once;
follow it with `bashcut batch status --wait 110`). Its steps are `review.run`, the `export` step (each of the preset's
`template.outputs`, default `youtube-1080`, `tiktok`, `shorts`; edit the file first for other outputs; audio normalised) and `export.chapters` (`platform` youtube, `write`). Into each project's `render/`
folder it leaves:

- `chapters-youtube.txt` from `export chapters --write` (a rule the platform's `chapters` fact fails is reported, not
  hidden; for another platform add an `export.chapters` step with its `platform`);
- the sidecar `.srt` / `.vtt` for every output whose `output.captions` mode is `sidecar` or `both`, written by the
  export itself.

BashCut has no batch step for `publish.json`, so write it yourself, per project, in `<project>/render/publish.json`:
per platform `{title, description, hashtags}` from section 6 (caps from `platforms get`, the chapter text in the
YouTube description). Never invent text the user has not seen.

Check each output has its chapters, sidecar and `publish.json` before telling the user it is ready.

## 8. After posting

- When the user posts, record the link: `bashcut export link --url URL --platform tiktok --posted-at YYYY-MM-DD
  [--export ID]` (`export history` lists the exports with their IDs; the latest by default).
- Later, with the platform's retention CSV or JSON: `bashcut outcomes import FILE [--export ID] [--platform …]`, then
  `bashcut outcomes map [--export ID]`: per section the raw drops and lifts with the words heard around them (±4 s by
  default). These are facts, not verdicts; hand them to `bc:self-learn` to propose lessons.
- For variety across videos, `bashcut project history --limit 10` compares recent projects (looks, captions, music,
  hook and cut numbers).
