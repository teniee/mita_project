# Restock my month

A 32-second vertical ad (9:16, and 4:5 for the Facebook feed) for the MITA plugin in ChatGPT.
It borrows a format people watch to relax: restocking an organiser. The organiser is a month.

![Moments from the film](preview.jpg)

## What happens

| Seconds | Picture | Voice |
| --- | --- | --- |
| 0–3 | The lid "My month" slides off a wooden box: four weeks across, Monday to Sunday down, savings on top | Restock my month with me. |
| 3–8 | House, phone, bulb, shield and car settle into their days | Bills first. Each one on its day. |
| 7–11 | 340 golden beads pour into savings, the counter runs to $500 | A little for future me. |
| 11–16 | Coffee, donuts, cupcakes and cookies, Monday to Thursday | Little treats? Obviously. |
| 16–19 | Fridays, Sundays, two Saturday dinners | Fun Fridays. Sunday groceries. |
| 19–24 | A big dinner does not fit into Saturday; the wall to the next Saturday slides over | Big dinner on Saturday? Next Saturday makes room. |
| 24–27 | Every day hops once, 28 of 28 days are planned | Month: restocked. |
| 27–32 | The lid closes and is the end card; the button is pressed once | MITA plans it, day by day. Try the plugin in ChatGPT. |

One camera, no cuts, no flashes, nothing red or alarming. Every landing has its own small sound and is one note of the tune.

## The figures are MITA's

`data/plan.json` holds the answers of the MITA server for a fictional account (February 2027, which starts on a
Monday and has exactly four weeks), reduced to what the film shows. Income $3,400, five bills, $500 savings,
one everyday purchase on each of the 28 days. A dinner of $84 on Saturday the 20th was planned at $60; MITA pays the
other $24 out of the dinner planned for Saturday the 27th, which keeps $36. In the picture the wall between the two
Saturdays moves by exactly two fifths of a pocket. `sh/ledger.py` compares every amount and every day in the film with that file.

## How it is made

Everything is computed: no stock footage, no generated images, no recorded sounds. The voice is synthetic (Kokoro-82M).

| File | What it does |
| --- | --- |
| `sh/plan.py` | the film as data: what lands where and when, camera, lines. Picture, sound and lettering all read it |
| `sh/kit.py`, `sh/things.py`, `sh/tray.py` | modelling kit, 21 little objects, the box, light and camera |
| `sh/beads.py` | the bead simulation; its knocks are also the sound of the beads |
| `sh/film.py` | builds the scene in Blender (Cycles), writes the movement as keyframes, renders frames with depth |
| `sh/taa.py` | steadies edges by borrowing from neighbouring frames along the camera's own movement |
| `sh/export.py`, `film/` | captions, price tags, counters and the print on the lid, placed through the same camera |
| `sh/voice.py`, `sh/takes.py`, `sh/words.py` | voice takes and the moment every word is said |
| `sh/sound.py`, `sh/mastering.py` | band, melody, close-up sounds, mix |
| `encode.sh` | joins the picture and the mix into the finished 9:16 and 4:5 files |

And the checks:

| File | Question |
| --- | --- |
| `sh/ledger.py` | does every amount and every day in the film agree with MITA's answers? |
| `sh/landings.py` | does every small sound start on the frame where its object lands? |
| `sh/steady.py` | is there a frame that flickers or stands in the wrong place? |
| `sh/check.py` | streams, length, frozen frames, flashes per second, loudness, shift of the sound; how much calmer the picture is than another film |
| `sh/calm.py`, `sh/onsets.py` | how sudden are the sounds, and which ones are the hardest? |
| `sh/clear.py`, `sh/hearmix.py`, `sh/phone.py` | how far the voice stands above the rest, what a speech recogniser hears, what is left on a phone's speaker |

```bash
python3 -m venv blender/venv && blender/venv/bin/pip install bpy numpy numba pillow scipy fonttools brotli OpenEXR
python3 -m venv audio && audio/bin/pip install numpy scipy soundfile pyloudnorm pillow pocketsphinx
mkdir -p out/snd
blender/venv/bin/python -I sh/beads.py out/beads.npz 340
blender/venv/bin/python -I sh/export.py
blender/venv/bin/python sh/film.py -- 1080,1920,4 0 960 1 "$PWD/out/final" exr   # about 2 hours on 4 cores
blender/venv/bin/python -I sh/taa.py out/final out/pic 0 960 2 960
(cd film && node render.js ../out/film.mkv 0 960) && echo "file 'film.mkv'" > out/parts.txt
audio/bin/python -I sh/sound.py out/snd/mix.wav out/snd
./encode.sh 9x16 out/restock_9x16.mp4 && ./encode.sh 4x5 out/restock_4x5.mp4
audio/bin/python -I sh/check.py out/restock_9x16.mp4 out/snd/mix.wav
```

The spoken lines are in `voice/final/`; `sh/voice.py` and `sh/takes.py` need the voice model described in
`docs/chatgpt-app/promo-video/`. `film/render.js` needs Playwright with Chromium, `encode.sh` needs ffmpeg. The fonts
come from `docs/chatgpt-app/promo-video/film/fonts/`; `fonts/sora800.ttf` is the 800 weight of Sora for Blender (OFL).

## Before it runs as an ad

- The call to action is true only while the plugin is public and can be found as "MITA Finance".
- ChatGPT is named in words only: no logo, no picture of its interface, and the end card says that MITA is independent.
- The voice is synthetic; label it where the platform asks for it.
