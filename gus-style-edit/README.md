# Gus Burton–style edits (IMG_6476 / 6477 / 6478 / 6479)

Built from the four talking-head clips. Style measured from Gus Burton's 10 most-viewed reels since April 2026
(`@gustavburton`, 2.3M–6.6M views each).

## Files
- `out/IMG_647X.mp4` – 1080x1920, 30fps (full quality). `out/IMG_647X-mobile.mp4` – 720x1280, small, plays reliably in phone previews.
- `out/IMG_647X.meta.json` – timeline: `drop_at` (where the song's drop should land) and the montage cut times.
- `build.py` – the pipeline. `asr.py` – transcription (Parakeet). `src/*.words.json` – word timings.
- Add Gus-style funny clips / pics of you to `footage/` and rerun `build.py` (see bottom) – they replace the placeholder montage.

## What was copied from Gus (measured)
| Gus does | In these edits |
|---|---|
| Hard jump cut on every phrase, no dead air | one cut per phrase, silence/filler removed |
| Alternating punch-in zooms | zoom cycle 1.0 / 1.2 / 1.08 / 1.28 per cut |
| Bold all-caps lower-third phrase captions, red highlight on key words | Inter Black 92px, 1-3 words, red on WIFE / PORSCHE / 911 / RING etc., pop-in |
| Silence ~1.5s then the beat drops (reel #3) | 0.45s silent freeze before a slowed line, 0.9s silent push-in before the drop |
| Emphasis lines slowed + deepened | 2 lines per video at 0.82x tape-slow (pitch drops with speed) |
| Ending montage cut on the bass hits, ~0.33s/cut (reel #1: 10 of 12 cuts within 0.15s of a hit, ~180 BPM) | 11 cuts at 0.34s, flash on each cut |
| Audio normalised -14 LUFS | same |

## Songs Gus uses (Shazam on 8s windows of his audio)
| Reel | Views | Song | Where |
|---|---|---|---|
| #1 "I am Gustav" | 6.6M | CRUSHTEKK (Slowed) – Silver Seraph | from ~8s (fast-cut ending) |
| #2 "We're all models" | 6.5M | Mist – EsDeeKid & Rico Ace | from ~5s |
| #3 "Ladies, don't flood the DMs" | 5.1M | Genie in a Bottle – Christina Aguilera | whole reel |
| #4 StepOne ad | 4.9M | Robot Rock – Daft Punk | ~40s on |
| #5 "Thank you for saving my career" | 4.5M | ELECTROSOULS (Ultra Slowed) – Hardx & NXZE | ~15s on |
| #9 "Sometimes you gotta be the bad guy" | 3.7M | Wild Thoughts – DJ Khaled ft. Rihanna & Bryson Tiller | inside the source clip |
| #10 "Still sinking in" | 3.6M | The Devil & the Huntsman – Sam Lee & Daniel Pemberton (+ Bruice-reverb – Postshee, Toxic Voltage – Dj Faandaro, 180db_130 slowed – budgetz) | 15-25s, 50-60s, 65s+ |
| #6, #7, #8 | | no match | |

**Use CRUSHTEKK (Slowed) – Silver Seraph** for these edits: the montage is cut at 0.34s (Gus #1 measured 0.325s). In Instagram's music picker,
search it and start the clip so its first drop lands on the video's `drop_at` time (below). No song is baked into the files.

## Timings (seconds in the output)
| Video | Length | Talk ends | Drop / montage starts | Slowed lines |
|---|---|---|---|---|
| IMG_6478 (21s hook, best first post) | 21.8 | 17.2 | 18.1 | "engagement ring", "that's stupid" |
| IMG_6476 (Claude lazy) | 40.6 | 36.0 | 36.9 | "ridiculously lazy", "hundred times a day" |
| IMG_6477 (love my wife) | 43.8 | 39.2 | 40.1 | "love my wife", "most beautiful" |
| IMG_6479 (day one, long) | 62.9 | 58.2 | 59.1 | "own engagement ring", "owe it to my wife" |

Montage cuts are every 0.34s from the drop (see each `.meta.json`).

## Caveats
- I can't hear audio; the slowed lines are chosen by content, not copied from Gus's exact moments. Gus's own slowdown spots were only inferred (reel #3, ~7.3-8.1s).
- The montage currently reuses crops of your own clips as placeholders.
- Captions come from speech recognition with fixes (Porsche 911, trial reels); proofread before posting.

## Re-run / add footage
```
python3 build.py IMG_6478 <source.mp4> --slow "engagement ring" --slow "stupid"
```
Drop clips or images into `footage/` first and the montage uses them instead (one per beat, in filename order).
