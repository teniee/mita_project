# I did it again

A vertical ad in the look of a phone video (9:16, and 4:5 for the Facebook feed) for the MITA plugin in ChatGPT.
A woman in her car confesses that the month's pay is gone after twenty days, asks what would stop that, and then shows
the plugin at home. She does not exist: picture and voice come from an open video model that ran on a plain processor.
43.6 seconds, 24 pictures a second, 1080 x 1920 and 1080 x 1350.

## Script

| Take | Where | Words |
| --- | --- | --- |
| hook | car, forehead on the wheel, the horn honks | I did it again. A whole month's pay, gone in twenty days. |
| coffee | car, iced coffee in hand | And I can't even tell you on what! No trip, nothing crazy. Just coffee, takeout, |
| bucks | car, the cup is lowered, then a guilty look ("and it's only tuesday") | "eh, it's only twelve bucks." |
| notebook | car, the budget notebook is held up and put away, her head falls back | And I do make a budget! It lasts, like, four days. So what is actually gonna stop me? |
| home | home, then in a small window in front of MITA's card | Okay. So there's a plugin in ChatGPT, MITA. You tell it what you make, your bills, what you wanna save. It splits the rest into days. |
| plan | in front of MITA's card | So it's not "eight hundred something for the month." It's "coffee, today, six bucks." Go over on Saturday? It takes it out of next Saturday. |
| free | home, then the end card | And it's free. Like, actually free. You've probably got ChatGPT already, so trying it costs you nothing. Open Plugins, find MITA Finance. |
| end | end card | (a quiet smile while the card can be read) |

## Rules the film keeps

- "Free" is only said about the plugin in ChatGPT, as in MITA's terms. The later mobile app has a paid plan.
- The person says "I" about the problem only. What MITA does is told as a fact, never as a result this person had.
- The label "AI-generated actor" stays on screen from the first to the last frame (`label` in `script/edit.json`), the
  files say it in their metadata, and the "AI-generated" switch of the ad platforms has to be on. New York's law on
  synthetic performers in ads and the licence of the video model both ask for the label. Only a film with a real person
  may set it to an empty string.
- No imitation of the ChatGPT screen and no OpenAI logo. What is shown is MITA's own card.
- The call "Open Plugins, find MITA Finance" is only true once the plugin is public.

## The figures are MITA's

`film/ui/` holds pictures of MITA's own calendar component, drawn with the MITA server's answers for a fictional account
in February 2027: income $3,400, bills $1,888.50, savings $500, $866.00 left for everyday spending, coffee $6.00 from
Monday to Thursday. The dinner on Saturday the 20th was planned at $60 and cost $84; the dinner on Saturday the 27th
goes from $60 to $36. The calendar is drawn for a phone 430 units wide: at 390 the first
day's "1,406" does not fit into its cell and loses part of the last digit (`.cell .amt` in the component).

## The person

The takes come from LTX-2.5 (Lightricks, 22 billion weights, distilled), an open model that makes picture and speech in
one go. `people/` holds what is needed to make more takes of the same woman:

| File | What it does |
| --- | --- |
| `prompts.py` | what happens in every take, in words |
| `te.py` | the words as the model reads them |
| `gen1.py` | first pass at half size; a take can go on from the last seconds of an earlier one, so face and voice stay |
| `gen2.py` | second pass at full size; sharp pictures of the earlier take stay in view, the sound is kept from the first pass |
| `dec.py`, `fastvae.py`, `src/conv.c` | pictures and sound from the result |
| `tone.py` | a stretch of a take with calmer skin as the beginning of the next one; otherwise the cheeks get redder every time |
| `ltx.py`, `src/dit.py`, `src/dit.c` | the model itself on a processor: needs Intel AMX, 16 GB of memory and patience (about 45 minutes for ten seconds on four cores) |

```bash
cd people && mkdir -p emb out dl/ltx25                      # the weights go to dl/ltx25
gcc -O3 -march=graniterapids -mprefer-vector-width=512 -fopenmp -shared -fPIC -o libdit.so src/dit.c -lm
gcc -O3 -march=graniterapids -mprefer-vector-width=512 -fopenmp -shared -fPIC -o libconv.so src/conv.c -lm
python te.py h6f                                            # the words
python gen1.py h6f:1:11:h5f_1.s2c:200:8                     # 11 seconds, going on from picture 200 of an earlier take
python dec.py out/h6f_1.s1.npz                              # the draft: judge acting and words here
python gen2.py h6f_1:7-33 && python dec.py out/h6f_1.s2.npz # the sharp version of the part that is used
python dec.py out/c3e_1.s2.npz:8-14                         # a second sharp part of the same take, on request
```

Weights: `unsloth/LTX-2.5-GGUF` on Hugging Face (22.8 GB in Q8_0 plus the two coders and the upscaler), not part of this
repository. Used with torch 2.15, diffusers 0.43, transformers 5.27. The LTX-2.x Community License allows commercial use free of charge below 10 million dollars of yearly
revenue and asks to say that the material is machine generated.

## How the film is put together

| File | What it does |
| --- | --- |
| `sh/take.sh`, `sh/frames.sh`, `sh/skin.py` | a finished take as single pictures: calmer skin colour, a little crisper, a trace of sensor noise |
| `sh/matte.py` | the person cut out for the scenes with the card |
| `sh/words.py`, `sh/cuts.py` | when every word is said (forced alignment of the known text); a check of the sound at every cut |
| `script/edit.json`, `sh/edit.py` | the cut, chosen by words, and the timeline that picture and sound read |
| `film/` | the picture: takes, captions, scenes with the card, end card |
| `sh/sound.py`, `sh/inst.py`, `sh/mastering.py` | the voice cut like the picture, small sounds, a soft beat from the solution on |
| `render.sh`, `encode.sh`, `sh/check.py` | frames, finished files, checks of streams, length, flashes and loudness |

`sh/gen.py` and `sh/jobs.py` are an earlier way, through a paid video service; this film does not use them.

The fonts come from `docs/chatgpt-app/promo-video/film/fonts/` and belong in `film/fonts/`. `sh/matte.py` needs an ISNet
model in ONNX format (`ISNET=path`), which is not part of this repository.

```bash
python sh/skin.py script/skin2.cube
CUBE=script/skin2.cube sh/take.sh home path/to/take.mkv    # hook, coffee, notebook, home; CUBE=none for bucks, plan, free, end
python sh/words.py home                                    # when every word is said (texts in script/lines.json)
python sh/edit.py && python sh/cuts.py                     # timeline; is a sound doubled or chopped at a cut?
python sh/matte.py home 136 258                            # cut-outs for the scenes with the card, also plan, free, end
python sh/sound.py out/mix.wav && ./render.sh a && ./encode.sh a 9x16 out/mix.wav out/film-9x16.mp4
python sh/check.py out/film-9x16.mp4 out/mix.wav
```
