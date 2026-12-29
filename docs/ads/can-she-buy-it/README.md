# Ad: "Can she buy it?", 25 s, 60 fps, 1080×1920 and 1080×1350

A guessing game in English for TikTok, Reels and the Facebook feed. Round one: she has $1,240 in the bank, the sneakers cost $90, everyone says yes, and it is a "Nope": rent, car, electric and phone are still to come, $24 is left. Round two: he has $140, the ticket costs $60, everyone says no, and it is a "Yep": his bills are paid. Then the point: "The bank shows what's there. MITA shows what's left.", MITA's own calendar, and "What's your number? Try MITA in ChatGPT. It's free. No bank login."

![Twelve moments of the film](preview.jpg)

The finished MP4s are not stored here. The frames of the people are not stored either (58 MB); the three source pictures are in the Figma file "MITA ad – generated images" in the owner's drafts.

| Part | Where |
|---|---|
| One plan for picture and sound (120 BPM, 50 beats = 25 s) | `film/tl.js` |
| What MITA answered for the two fictional accounts on February 24, 2027 | `plan/she.json`, `plan/he.json` |
| Drawing kit; heroes and game pieces with the two layouts; the four scenes; transitions | `film/core.js`, `game.js`, `scenes.js`, `main.js` |
| Objects and the pieces of MITA's real card (server 2.15.1) | `pic/`; stickers made by `sh/things.py` |
| People: enlarged, cut out, in-between frames, sticker edge, top of the hair | `sh/up.py`, `dome.py`, `prior.py`, `cutgrey.py`, `align.py`, `seq.py`, `tops.py` |
| The pair at the end | frames `duoA`, `duoB` of `../paycheck-vs-the-month` |
| Voices (synthetic, Kokoro-82M, Apache-2.0) | `voice/final/`; made by `sh/voice.py` |
| Music and effects (synthesised, no samples) and the mix | `sh/score.py`, with instruments of the two earlier films |

## Build

Needs Node with Playwright (Chromium), ffmpeg, and Python with numpy, scipy, soundfile, pyloudnorm. The picture tools also need Pillow, OpenCV, PyMatting, PyTorch and the weights named in them.

```bash
python sh/score.py out/mix.wav out/parts                       # -14 LUFS; works from this folder alone
node film/shot.js sheet.jpg 4 270 1.2 10.8 28.6 48             # single moments: columns, width, beats; "safe" before the beats shows the platform margins
node film/strip.js strip.jpg 7 13 .15 14                       # small frames in a row, to judge a movement
node film/render.js out/ad-9x16.mp4 out/mix.wav                # about 4 minutes on 4 cores, encodes in one go, no intermediate files
node film/render.js out/ad-4x5.mp4 out/mix.wav 45              # own layout, cropped to 1080 x 1350
```

The film needs the frames of the people in `stk/` and the pair in `../paycheck-vs-the-month/stk/`.

Checks: `sh/check.py film.mp4 out/mix.wav` (sums against `plan/`, streams, length, flashes, loudness), `sh/clear.py out/mix.wav out/parts` (every spoken line stands above music and effects), `node film/cmp.js film.mp4 [45] frame …` (the finished film against the canvas).

## What must stay true

- Every figure belongs to `plan/`: she 1,240 − 900 − 190 − 81 − 45 = 24, he 140 with nothing more to pay. "In the bank" is the number the characters look at. MITA does not read it: the card says "your budget, not your bank balance". Do not suggest that MITA sees an account or moves money.
- "It's free" is true for MITA in ChatGPT only. "No bank login" is true because MITA has no bank connection. Change the ad if either changes.
- The call is true only once the plugin is public in ChatGPT. Do not run the ad before that.
- The people are AI-generated and the end card says so. Switch on the AI-content label of the platform when the ad is uploaded.
- ChatGPT is named in words only: no OpenAI logo, no ChatGPT screenshot or imitated ChatGPT screen, and the note that the product is independent stays on the end card (https://openai.com/brand/).
- Do not tell the viewer that they are short of money: the two rounds are about invented people, and the last line asks a question.
