# Ad: "Paycheck vs. the Month", 30 s, 60 fps, 1080×1920 and 1080×1350

Paid-social ad in English for TikTok, Reels and the Facebook feed. The problem first: a paycheck fights the month and is knocked out on day 23. Then the same month with a MITA plan. The call at the end: "Try the MITA plugin in ChatGPT".

![Twelve moments of the film](preview.jpg)

The finished MP4s are not stored here. The pictures of the people are not stored here either (about 400 MB of frames); the 11 source pictures are in the Figma file "MITA ad – generated images" in the owner's drafts.

| Part | Where |
|---|---|
| Timeline shared by picture, voice and music (140 BPM, 70 beats = 30 s) | `film/tl.json`; `sh/data.py` writes it with the plan figures and mouth timings into `film/data.js` |
| Drawing kit: score board, price labels, receipt, coins, blows | `film/core.js` |
| Beats 0–28: payday, title, ten blows, K.O. | `film/s1.js` |
| Beats 28–70: the friend, the plan, round two, the end card | `film/s2.js` |
| People: cut into cells, enlarged, cut out, in-between frames, sticker edge | `sh/cells.py`, `esr.py`, `matte2.py`, `seq.py` + `rife.py`, `warp.py`, `vis.py`, `phone2.py`, `stick.py`, `sprites.py` |
| Voices (synthetic, Kokoro-82M, Apache-2.0) and mouth timings | `voice/final/`; made by `sh/voices.py`, `sh/lips.py` |
| Music and effects (synthesised, no samples) and the mix | `sh/inst.py`, `sh/sound.py`, `sh/mastering.py` |

## Build

Needs Node with Playwright (Chromium), ffmpeg, and Python with numpy, scipy, soundfile, pyloudnorm, Pillow, OpenCV. The film also needs the frames of the people in `stk/`, `seq/friend/`, `cut/` and `spr/` next to `film/`: run the picture scripts from the table on the source pictures (PyTorch; weights of Real-ESRGAN, BSD-3, and RIFE, MIT).

```bash
python sh/data.py                                  # timeline + plan figures -> film/data.js; needs the frame lists and MITA's saved answers,
                                                   # which are not stored here, so film/data.js is stored ready-made
python sh/sound.py                                 # -> sound/master.wav (-13.6 LUFS) and the stems; works from this folder alone
node film/shot.js sheet.jpg 4 275 1.3 13.5 26.6 66 # single moments: columns, width, beats; "safe" before the beats shows the platform margins
node film/prev.js draft.mp4 0 875 30               # quick small draft: first frame, last frame, frames per second

export FILM_PAGE=../../../ads/paycheck-vs-the-month/film/ad-9x16.html R=../../chatgpt-app/promo-video/film/render.js
mkdir -p final                                     # full quality with motion blur, about 7 minutes in four parts on 4 cores
node $R final/m0.mp4 0 400 4 & node $R final/m1.mp4 400 830 4 & node $R final/m2.mp4 830 1320 4 & node $R final/m3.mp4 1320 1543 4 & wait
# the end card is laid out separately for the two formats
node $R final/end_9x16_0.mp4 1543 1672 4 & node $R final/end_9x16_1.mp4 1672 1800 4 & wait
export FILM_QUERY='?45=1'; node $R final/end_4x5_0.mp4 1543 1672 4 & node $R final/end_4x5_1.mp4 1672 1800 4 & wait; unset FILM_QUERY
./encode.sh 9x16 ad-9x16.mp4 ; ./encode.sh 4x5 ad-4x5.mp4
```

Checks: `sh/ledger.py` (every amount adds up to the cent), `sh/flash3.py` (at most three flashes a second), `sh/sync.py` (each blow sounds when it is seen), `sh/clear.py` (the spoken lines stand above music and effects), `sh/adcheck.py` (streams, joints, loudness).

## What must stay true

- The plan figures belong to the same fictional account as in `docs/chatgpt-app/promo-video` and were computed by MITA's own server code: income $4,200, bills $1,904.49, savings $500, everyday $1,055, $448.30 left on day 23, $364.30 after the $84 dinner, dining out on January 30 lowered from $60 to $36. The first round (rent to coffee) is invented and adds up to exactly $4,200.00.
- The people are AI-generated and the end card says so. Switch on the AI-content label of the platform when the ad is uploaded.
- The call "Try the MITA plugin in ChatGPT" and the line "Open Plugins, find MITA Finance" are true only once the plugin is public in ChatGPT under the name "MITA Finance". Do not run the ad before that, and change the line if the listing gets another name.
- ChatGPT is named in words only. OpenAI's brand guidelines (https://openai.com/brand/) allow "Try the … plugin in ChatGPT", ask for a clear note that the product is independent, and do not allow OpenAI logos, ChatGPT screenshots or imitated ChatGPT screens in promotional material without written permission. Keep the note on the end card.
- Do not add claims the product does not support: bank connection, payments, investing, "safe to spend", price, ratings. Do not tell the viewer that they are short of money: Meta does not allow ads that imply a person's financial status.
