"""acted takes of every line (Qwen3-TTS VoiceDesign 1.7B, Apache-2.0): voices from a description, nobody's own voice.
h: the heroine (the same voice as in the-23rd-is-calling), m: her big friend, f: the friend with the round sunglasses, g: grandma, b: the budget itself, v: the narrator
takes.py model-folder first-seed last-seed [line ...]      -> $MITA_TAKES/<line>_<seed>.flac; sh/voice.py says which takes the film uses"""
import sys, os, time, torch, soundfile as sf; from qwen_tts import Qwen3TTSModel; O = os.environ['MITA_TAKES']; torch.set_num_threads(int(os.environ.get('THREADS', 4)))
SHE = "The speaker is a young American woman in her late twenties with a warm, slightly husky mezzo voice and a natural, everyday way of talking. Clean close microphone, no music, no noise. "
SAD = SHE + "She stands at a silly little funeral in her backyard, in tears, over-dramatic comedy acting. "
BIG = "A big bearded American man in his thirties with a deep chest voice who cries like a baby. Clean close microphone, no music, no noise. Over-dramatic comedy acting. "
COOL = "An American woman in her thirties with a low, dry, smoky alto voice, completely deadpan, bored and unimpressed. Clean close microphone, no music, no noise. Natural deadpan comedy acting. "
OLD = "A lively American grandmother in her seventies with a thin, a little shaky, high voice. Clean close microphone, no music, no noise. Comedy acting. "
BUD = "A tiny, furious cartoon character: a small raspy man with a high, scratchy, theatrical New York voice, always indignant, very funny, full of energy. Clean close microphone, no music, no noise. "
NAR = "A relaxed, friendly American man in his thirties with a warm, clear baritone voice and a smile in the voice. He narrates a short commercial: easy, confident, never pushy, natural pace. Clean close microphone, no music, no noise. "
L = dict(
 m1=("It was so YOUNG!", BIG + "He sobs and wails, the voice cracks and jumps up on the word young, which is long and tearful."),
 m2=("Oh-ho-ho, no, no...", BIG + "He sobs without words, sniffing, shaking."),
 m3=("AAAAAH!", BIG + "He screams in shock, high and short."),
 f1=("How did it happen?", COOL + "She asks flatly, without any feeling, like a detective."),
 f2=("Wait. Where'd you get the shoebox?", COOL + "A short pause after wait. She becomes suspicious, slowly, the voice goes up a little on shoebox."),
 h1=("Brunch.", SAD + "One single word, small, trembling, full of shame, almost a sob."),
 h2=("Twenty dollars over. On the SIXTH!", SAD + "She sobs the first sentence, then wails the second one, the word sixth is long and high."),
 h3=("The month was ALREADY ruined!", SAD + "Caught in the act, she defends herself loudly and guiltily, half crying, the word already is stressed."),
 h4=("And... the boots?", SHE + "She asks in a small, shy, hopeful voice, a pause after and, then the voice goes up."),
 h5=("AAAAAH!", SHE + "She screams in shock, high, short and funny."),
 g1=("AAAAAH!", OLD + "She screams in shock, high, short and funny."),
 b1=("I'm not DEAD!", BUD + "He shouts at the top of his voice, outraged. The word dead is the loudest."),
 b1s=("I'm still ALIVE!", BUD + "He shouts at the top of his voice, outraged. The word alive is the loudest."),
 b2=("It's TWENTY BUCKS!", BUD + "He yells, completely exasperated, as if everybody around him were crazy."),
 b3=("Just ask Meetah!", BUD + "He says it impatiently and quickly, as if it were the most obvious thing in the world. He says the name Meetah very clearly, MEE-tah, with a crisp T."),
 b4=("The boots go BACK!", BUD + "Strict and dry, a final order, short words, the word back is the loudest."),
 v1=("Meetah takes it from next Saturday. Rent and savings stay put.", NAR + "He says the name Meetah very clearly, MEE-tah, with a crisp T."),
 v2=("One brunch can't kill a month.", NAR + "One short, warm sentence with a wink. The word kill is stressed."),
 v2s=("One brunch can't ruin a month.", NAR + "One short, warm sentence with a wink. The word ruin is stressed."))
if __name__ == '__main__':
    m = Qwen3TTSModel.from_pretrained(sys.argv[1], device_map='cpu', dtype=torch.bfloat16, attn_implementation='sdpa'); os.makedirs(O, exist_ok=True)
    for s in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
        for k in sys.argv[4:] or L:
            p = f'{O}/{k}_{s}.flac'
            if os.path.exists(p): continue
            t = time.time(); torch.manual_seed(1000 * s + sum(map(ord, k))); w, sr = m.generate_voice_design(text=L[k][0], language='English', instruct=L[k][1], max_new_tokens=110); sf.write(p, w[0], sr); print(k, s, round(len(w[0]) / sr, 2), 's', round(time.time() - t, 1), flush=True)
