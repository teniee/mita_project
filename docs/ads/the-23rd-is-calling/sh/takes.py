"""acted takes of every line (Qwen3-TTS VoiceDesign 1.7B, Apache-2.0): voices from a description, nobody's own voice.  One woman in two moods, one narrator.
takes.py model-folder first-seed last-seed [line ...]      -> $MITA_TAKES/<line>_<seed>.flac; sh/voice.py says which takes the film uses"""
import sys, os, torch, soundfile as sf; from qwen_tts import Qwen3TTSModel; O = os.environ['MITA_TAKES']
WHO = "The speaker is a young American woman in her late twenties with a warm, slightly husky mezzo voice and a natural, everyday way of talking. Clean close microphone, no music, no noise. "
DAY = WHO + "It is payday: she sounds bright, bubbly and carefree. She talks on the phone, natural comedy acting. "
LATE = WHO + "It is the end of a long month: she sounds tired, dry and a little hoarse. She talks on the phone, natural deadpan comedy acting. "
NAR = "A relaxed, friendly American man in his thirties with a warm, clear baritone voice and a smile in the voice. He narrates a short commercial: easy, confident, never pushy, natural pace. Clean close microphone, no music, no noise. "
CLEAR = " He says the name Meetah very clearly, MEE-tah, with a crisp T."
L = dict(
 b1=("Hey. It's you. From the twenty-third. Put the candle down!", LATE + "She starts low and conspiratorial, almost whispering, and then suddenly barks the last sentence as an order."),
 b1q=("Put the candle DOWN!", LATE + "She suddenly barks it as a loud, sharp order, like a police officer. The word down is the loudest."),
 b2=("We have eleven dollars left.", LATE + "She says it completely flat and hollow, slowly, like terrible news."),
 b3=("Total.", LATE + "One single dry, low, final word."),
 b4x=("We can't EAT a candle!", LATE + "She completely loses it and yells into the phone, exasperated and funny. The word eat is by far the loudest and longest."),
 b5=("Ask Meeta! For you, it's still the first!", LATE + "Urgent and suddenly full of hope, quick, she pushes the other one to act. The word first is stressed."),
 b6=("Wait. We have groceries?!", LATE + "She stops, amazed, and then her voice jumps up in joyful disbelief on the word groceries."),
 b7=("It's in the plan.", WHO + "Warm, happy, relaxed and a little smug, with a smile, slowly."),
 a1=("Eleven dollars... a day?", DAY + "She asks full of naive hope, a small pause, then the voice goes up."),
 a2=("But it's sandalwood!", DAY + "She whines and pleads like a child in a shop, stretching the word sandalwood."),
 a3=("Okay, okay! What do I do?", DAY + "She gives in, flustered and quick, then asks for real."),
 a4=("And the candle?", DAY + "She asks in a small, shy, hopeful voice."),
 v1=("Meeta lays out the whole month. The twenty-third, too.", NAR),
 v2x=("So... what does YOUR twenty-third look like?", NAR + "A curious, friendly question to the listener. Every word is clear. A warm, curious question that goes up at the end."),
 v3x=("Try Meetah in Chat G P T. It's free. No bank login.", NAR + "Three short clear sentences." + CLEAR))
m = Qwen3TTSModel.from_pretrained(sys.argv[1], device_map='cpu', dtype=torch.bfloat16, attn_implementation='sdpa'); os.makedirs(O, exist_ok=True)
for s in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
    for k in sys.argv[4:] or L:
        p = f'{O}/{k}_{s}.flac'
        if os.path.exists(p): continue
        torch.manual_seed(1000 * s + sum(map(ord, k))); w, sr = m.generate_voice_design(text=L[k][0], language='English', instruct=L[k][1], max_new_tokens=110); sf.write(p, w[0], sr); print(k, s, round(len(w[0]) / sr, 2), 's', flush=True)
