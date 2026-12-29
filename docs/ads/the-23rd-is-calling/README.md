# Ad: "The 23rd is calling", 32 s, 60 fps, 1080×1920 and 1080×1350

A small comedy in English for Instagram, TikTok and Facebook. It is payday, she has just bought a $38 candle, and her phone rings: it is she herself, calling from the 23rd. "Put the candle down! We have eleven dollars left." – "Eleven dollars... a day?" – "Total." – "But it's sandalwood!" – "We can't EAT a candle!" – "What do I do?" – "Ask MITA! For you, it's still the first!" MITA lays out the whole month, the 23rd too, and the evening of the 23rd changes: a light, groceries, dinner. "And the candle?" – "It's in the plan." Then: "What does your 23rd look like? Try MITA in ChatGPT. It's free. No bank login."

![Twelve moments of the film](preview.jpg)

The finished MP4s are not stored here. The woman's poses and the maps that move her face are not stored either (54 MB); the four source sheets are in the Figma file "MITA ad – generated images" in the owner's drafts.

| Part | Where |
|---|---|
| One plan for picture and sound (120 BPM, 64 beats = 32 s) | `film/tl.js` |
| What MITA answered for the fictional account, February 2027 | `plan/month.json`; its calendar card (server 2.15.1): `pic/month.png` |
| Speech bubbles, two worlds, the line between them; the scenes; both layouts | `film/parts.js`, `scenes.js`, `main.js` |
| The puppet: jaw, lips, eyelids, brows, night colours and candle light in one WebGL2 shader | `film/puppet.js`, `film/rig.js`; maps made by `sh/rig.py` from 478 points of the face |
| When which sound is spoken, and how the mouth moves | `film/say.js`, made by `sh/lips.py` and `phones.py` |
| Poses and things: sheets cut apart, hair completed, enlarged, cut out | `sh/split.py`, `dome.py`, `up.py`, `prior.py`, `cutgrey.py`, `face.py`; things as stickers in `pic/`, made by `things.py` |
| Voices (synthetic, from descriptions, Qwen3-TTS 1.7B VoiceDesign, Apache-2.0) | `voice/final/`; `sh/takes.py` makes takes, `sh/voice.py` picks and cuts them |
| Music and effects (synthesised, no samples) and the mix | `sh/score.py`, with instruments of the earlier films |

Drawing kit, logo and the small icons in the calendar come from `../can-she-buy-it`.

## Build

Needs Node with Playwright (Chromium), ffmpeg, and Python with numpy, scipy, soundfile, pyloudnorm. The picture tools also need Pillow, OpenCV, PyMatting, PyTorch, onnxruntime, MediaPipe and the weights named in them; `phones.py` needs pocketsphinx.

```bash
python sh/score.py out/mix.wav out/parts                       # -14 LUFS; works without the poses
node film/shot.js sheet.jpg 4 270 .45 4.3 16.3 24.6            # single moments: columns, width, seconds; "safe" before the seconds shows the platform margins
FILM_QUERY='?45=1' node film/shot.js sheet.jpg 4 270 .45 4.3   # the same in the 4:5 layout
node film/strip.js strip.jpg 3.9 4.6 .05 14                    # small frames in a row, to judge a movement
node film/render.js out/ad-9x16.mp4 out/mix.wav                # about 6 minutes on 4 cores, encodes in one go, no intermediate files
node film/render.js out/ad-4x5.mp4 out/mix.wav 45              # own layout, cropped to 1080 x 1350
```

The film needs `stk/` and `film/rig/`. From the four sheets in `img/` (`day.png`, `night.png`, `hook.png`, `props.png`):

```bash
python sh/split.py day night hook props
python sh/dome.py day 13 night 22 hook 5
P="$(echo {day,night,hook}{0..5})"; Q="$(echo props{0..5})"
python sh/up.py 4 $P $Q                                        # about 40 s a picture on 4 cores
python sh/prior.py medium.onnx $P $Q
python sh/cutgrey.py 1200 $P $Q
python sh/face.py face_landmarker.task $P
python sh/rig.py $P
python sh/things.py
```

Checks: `sh/check.py film.mp4 out/mix.wav` (sums against `plan/`, streams, length, flashes, loudness), `sh/clear.py out/mix.wav out/parts` (every spoken line stands above music and effects), `sh/hear.py whisper-folder out/mix.wav` (does a recogniser understand every line alone and in the mix), `sh/seemix.py out/mix.wav out/parts mix.jpg` (a picture of the mix), `node film/cmp.js film.mp4 [45] frame …` (the finished film against the canvas).

## What must stay true

- Every figure in the calendar and on the two day tiles belongs to `plan/month.json`: groceries $85 on the 23rd, candle $38 on the 17th, 2,150 planned on dates + 250 savings = 2,400 income. Change the account, ask MITA again, then change the film.
- "$11 left" is what the character says about her own purse. MITA does not read an account and does not know it. Do not suggest that MITA sees a balance, moves money, or tells anyone what is safe to spend today.
- MITA lays out the month that the person describes. It does not promise groceries: the film shows a plan with groceries in it.
- "It's free" is true for MITA in ChatGPT only. "No bank login" is true because MITA has no bank connection. Change the ad if either changes.
- The call is true only once the plugin is public in ChatGPT. Do not run the ad before that.
- The woman is AI-generated and the end card says so. Switch on the AI-content label of the platform when the ad is uploaded.
- ChatGPT is named in words only: no OpenAI logo, no ChatGPT screenshot or imitated ChatGPT screen, and the note that the product is independent stays on the end card (https://openai.com/brand/).
- Her phone is a drawn thing with a portrait and a date. Do not give it buttons or the look of a real call screen: platforms refuse ads that imitate the system.
- Do not tell the viewer that they are short of money: the story is about an invented woman, and the last line asks a question.
