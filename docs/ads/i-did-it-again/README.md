# I did it again

A vertical ad in the look of a phone video (9:16, and 4:5 for the Facebook feed) for the MITA plugin in ChatGPT.
One person confesses that the month's pay is gone after twenty days, asks what would stop that, and shows the plugin.

**State:** script, captions, scenes with MITA's card, sound and assembly are ready. The six takes of the person are
still missing. They can come from Google's video model (`sh/jobs.py`, `sh/gen.py`) or from a real person with a phone.

## Script

| Take | Where | Words |
| --- | --- | --- |
| 1 hook | car, forehead on the wheel, the horn honks | I did it again. A whole month's pay, gone in twenty days. |
| 2 problem | car, iced coffee in hand | And I can't even tell you on what! No trip, nothing crazy. Just coffee, takeout, "eh, it's only twelve bucks." |
| 3 problem, question | car | And I do make a budget! It lasts, like, four days. So what is actually gonna stop me? |
| 4 solution | home, then in front of MITA's card | Okay. So there's a plugin in ChatGPT, MITA. You tell it what you make, your bills, what you wanna save. It splits the rest into days. |
| 5 solution | in front of MITA's card | So it's not "eight hundred something for the month." It's "coffee, today, six bucks." Go over on Saturday? It takes it out of next Saturday. |
| 6 free, call | home, then the end card | And it's free. Like, actually free. You've probably got ChatGPT already, so trying it costs you nothing. Open Plugins, find MITA Finance. |

## Rules the film keeps

- "Free" is only said about the plugin in ChatGPT, as in MITA's terms. The later mobile app has a paid plan.
- The person says "I" about the problem only. What MITA does is told as a fact, never as a result this person had.
- With a generated person the label "AI-generated actor" stays on screen from the first to the last frame
  (`label` in `script/edit.json`) and the "AI-generated" switch of the ad platforms has to be on.
  With a real person the label is set to an empty string.
- No imitation of the ChatGPT screen and no OpenAI logo. What is shown is MITA's own card.
- The call "Open Plugins, find MITA Finance" is only true once the plugin is public.

## The figures are MITA's

`film/ui/` holds pictures of MITA's own calendar component, drawn with the MITA server's answers for a fictional account
in February 2027: income $3,400, bills $1,888.50, savings $500, $866.00 left for everyday spending, coffee $6.00 from
Monday to Thursday. The dinner on Saturday the 20th was planned at $60 and cost $84; the dinner on Saturday the 27th
goes from $60 to $36.

## How it is put together

| File | What it does |
| --- | --- |
| `sh/jobs.py`, `sh/gen.py` | the orders for the takes and the call to the video model; stops at a spending limit |
| `sh/frames.sh`, `sh/matte.py` | single pictures of a take; the person cut out for the scenes with the card |
| `sh/words.py` | when every word is said (forced alignment of the known text) |
| `script/edit.json`, `sh/edit.py` | the cut, chosen by words, and the timeline that picture and sound read |
| `film/` | the picture: takes, captions, scenes with the card, end card |
| `sh/sound.py`, `sh/inst.py`, `sh/mastering.py` | the voice cut like the picture, small sounds, a soft beat from the solution on |
| `render.sh`, `encode.sh`, `sh/check.py` | frames, finished files, checks of streams, length, flashes and loudness |

The fonts come from `docs/chatgpt-app/promo-video/film/fonts/` and belong in `film/fonts/`. `sh/matte.py` needs an ISNet
model in ONNX format (`ISNET=path`), which is not part of this repository.

```bash
sh/frames.sh t1w && python sh/matte.py t4w      # pictures of the takes, cut-outs
python sh/words.py s1 s2 && python sh/edit.py   # words, timeline
python sh/sound.py out/mix.wav && ./render.sh a && ./encode.sh a 9x16 out/mix.wav out/film-9x16.mp4
```
