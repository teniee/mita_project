# Ad: "RIP my budget", 35 s, 60 fps, 1080×1920 and 1080×1350

A small comedy in English for Instagram, TikTok and Facebook. Rain, black umbrellas, a gravestone "MY BUDGET, Feb 1 – Feb 6", a shoebox for a coffin. "It was so YOUNG!" – "How did it happen?" – "…Brunch. Twenty dollars over. On the SIXTH!" – "Wait. Where'd you get the shoebox?" (New boots.) – "The month was ALREADY ruined!" Knock, knock, knock. The lid flies off: "I'm not DEAD! It's TWENTY BUCKS! Just ask MITA!" MITA takes the $20 from next Saturday; rent and savings stay where they are. Sun, coloured umbrellas, a party. "And… the boots?" – "The boots go BACK." A second stone: "THE BOOTS, Feb 6 – Feb 6". Then: "One brunch can't kill a month. Try MITA in ChatGPT. It's free. No bank login."

![Twelve moments of the film](preview.jpg)

The heroine is the one of `../the-23rd-is-calling`. The paid version (`ads`) is the same film without the words "dead", "death" and "kill": the card says "WHAT HAPPENED", the budget shouts "I'm still ALIVE!", and the last line is "One brunch can't ruin a month."

The finished MP4s are not stored here. The poses and the maps that move the faces are not stored either (54 MB); the four source sheets are in the Figma file "MITA ad – generated images" in the owner's drafts.

| Part | Where |
|---|---|
| One plan for picture and sound | `film/tl.js` |
| What MITA answered for the fictional account before and after the brunch, February 2027 | `plan/month.json`; its two calendars (server 2.15.1): `pic/month_before.png`, `pic/month_after.png` |
| One backyard with a camera in it, the scenes, both layouts | `film/scenes.js`, `film/main.js` |
| Speech bubbles, people, the budget that lives, shoebox, weather | `film/parts.js` |
| The puppet: jaw, lips, eyelids, brows in one WebGL2 shader | `../the-23rd-is-calling/film/puppet.js`, `film/rig.js` |
| When which sound is spoken, and how the mouth moves | `film/say.js`, made by `sh/lips.py` and `phones.py` |
| Things as stickers | `pic/`, made by `sh/things.py` |
| Voices (synthetic, from descriptions, Qwen3-TTS 1.7B VoiceDesign, Apache-2.0) | `voice/final/`; `sh/takes.py` makes takes, `sh/voice.py` picks and cuts them |
| The band: Chopin's funeral march (1839) in the rain, and the same tune in major as New Orleans plays it on the way home | `sh/band.py`, notes in `sh/score.py`; sound font FluidR3 GM (MIT licence) |
| Effects and the mix | `sh/score.py`, with instruments of the earlier films |

Drawing kit, logo and small icons come from `../can-she-buy-it`.

## Build

Needs Node with Playwright (Chromium), ffmpeg, FluidSynth with `fluid-soundfont-gm`, and Python with numpy, scipy, soundfile, pyloudnorm. The picture tools need more; `../the-23rd-is-calling/README.md` lists it.

```bash
python sh/score.py out/mix.wav out/parts                       # -14 LUFS; works without the poses
python sh/score.py out/mix_ads.wav ads                         # the sound of the paid version
node film/shot.js sheet.jpg 4 270 .45 4.9 15.0 20.8            # single moments: columns, width, seconds; "safe" before the seconds shows the platform margins
FILM_QUERY='?45=1' node film/shot.js sheet.jpg 4 270 .45 4.9   # the 4:5 layout; '?ads=1' the paid version
node film/strip.js strip.jpg 13.6 14.4 .05 16                  # small frames in a row, to judge a movement
node film/render.js out/9x16.mp4 out/mix.wav                   # about 12 minutes on 4 cores, encodes in one go
node film/render.js out/4x5.mp4 out/mix.wav 45                 # own layout, cropped to 1080 x 1350
node film/render.js out/paid-9x16.mp4 out/mix_ads.wav ads      # the paid version; also: 45 ads
```

The film needs `stk/` and `film/rig/`. From the four sheets in `img/` (`she.png`, `friends.png`, `more.png`, `props.png`), with the tools of the last film:

```bash
export FILM="$PWD"; T=../the-23rd-is-calling/sh
python $T/split.py she friends more props
python $T/dome.py she 13 more 10 friends 6
( cd tile; for i in 0 1 2; do cp d_friends$i.png d_man$i.png; cp d_friends$((i+3)).png d_red$i.png; cp d_more$i.png d_gran$i.png; cp d_more$((i+3)).png d_she$((i+6)).png; done )
P="$(echo she{0..8} {man,red,gran}{0..2})"; Q="$(echo props{0..5})"
python $T/up.py 4 $P $Q                                        # about 40 s a picture on 4 cores
python $T/prior.py medium.onnx $P $Q
python $T/cutgrey.py 1200 $P $Q
python $T/face.py face_landmarker.task $P
python $T/rig.py $P
python sh/things.py
```

Checks: `sh/check.py film.mp4 out/mix.wav` (sums against `plan/`, the words of the paid version, streams, length, flashes, loudness). With `FILM="$PWD"`: `$T/hear.py whisper-folder out/mix.wav b1s v2s` (does a recogniser understand every line alone and in the mix; the last names are the lines of the other version) and `$T/seemix.py out/mix.wav out/parts mix.jpg` (a picture of the mix).

## What must stay true

- Every figure belongs to `plan/month.json`: brunch $70 where $50 was planned, February 6; MITA takes the $20 from February 13 (50 → 30) and changes no other day; rent $950 and savings $250 stay. Change the account, ask MITA again, then change the film.
- MITA changes the plan. It does not move money, read an account or know a balance, and it does not say what is safe to spend. The boots are the character's own problem: MITA does not judge them.
- The film does not promise that a month always works out. It shows one overspend of $20 that fits into one invented month.
- "It's free" is true for MITA in ChatGPT only. "No bank login" is true because MITA has no bank connection. Change the ad if either changes.
- The call is true only once the plugin is public in ChatGPT. Do not run the ad before that.
- The people are AI-generated and the end card says so. Switch on the AI-content label of the platform when the ad is uploaded.
- ChatGPT is named in words only: no OpenAI logo, no ChatGPT screenshot or imitated ChatGPT screen, and the note that the product is independent stays on the end card (https://openai.com/brand/).
- What is buried is a sheet of paper and a pair of boots. Nobody dies, nobody is ill, and no text tells the viewer that they are short of money. For paid placements use the `ads` version.
