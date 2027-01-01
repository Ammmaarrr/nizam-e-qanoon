"""The courtroom's voices, designed and measured (D-434). Runs on a Kaggle GPU, or on its CPU when none is free.

VoxCPM2 (openbmb, Apache-2.0, 48 kHz) makes a voice from a description, so no part copies a real person. Each part is
described as the research on courtroom delivery suggests (docs/COURT-VOICES.md) and born speaking Hindi, whose speakers and
Urdu's share their sounds; it then reads an English line, which is the reference the court's lines are made from. voice_score_kernel.py measures what this makes, apart, so
that a fault in a scorer never costs a GPU session. Output: out/<part>/*.wav, out/made.jsonl. The time budget is __HOURS__ (hours, then the parts to do
if not all); the most needed parts come first.
"""
import json, os, subprocess, sys, time, traceback
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True); T0 = time.time(); ASK = "__HOURS__".split(); HOURS = float(ASK[0]); ONLY = ASK[1].split(",") if len(ASK) > 1 else []   # "3" or "1 judge_01,clerk_01"
def log(*a): print(f"{time.time() - T0:7.0f}", *a, flush=True)
def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True); log(" ".join(a)[-120:], r.returncode, r.stderr[-1500:] if r.returncode else ""); return r.returncode
sh(sys.executable, "-m", "pip", "install", "-q", "voxcpm", "soundfile", "huggingface_hub")
import numpy as np, soundfile as sf, torch
CUDA = torch.cuda.is_available(); DEV = "cuda" if CUDA else "cpu"; log("torch", torch.__version__, DEV, os.cpu_count(), "cores")

# ---- who speaks, and how: two or three descriptions of the same person
PARTS = {
 "judge_01": dict(say="Counsel, this Court has read the record. It does not need to be told what it says. It needs to be told, why it matters.",
   hindi="वकील साहब, अदालत ने रिकॉर्ड पढ़ लिया है। हमें यह मत बताइए कि उसमें क्या लिखा है। यह बताइए, कि उससे फ़र्क़ क्या पड़ता है।",
   as_=["An elderly Pakistani judge, male, late sixties, deep low gravelly voice, slow and unhurried, quietly authoritative, long pauses", "A senior High Court judge from Lahore, male, sixty-five, warm deep baritone, measured and wise, speaks softly with total command", "A grave old judge, male, very deep resonant chest voice, calm, stern, weighs every word"]),
 "prosecutor_01": dict(say="You saw him. You saw him, at twenty past eight, under that light, walking away from a dying man. Did you, or did you not?",
   hindi="आपने उसे देखा। आठ बज कर बीस मिनट पर, उस रौशनी में, एक मरते हुए आदमी से दूर जाते हुए। देखा, या नहीं देखा?",
   as_=["A veteran criminal lawyer from Lahore, male, fifty, big deep theatrical voice, commanding, sarcastic, builds pressure and then stops", "A sharp public prosecutor, male, forty-five, strong low voice, forceful and controlled, hits the last word", "A famous trial lawyer, male, late forties, rich dark voice, intense, confident, enjoys the room"]),
 "defence_01": dict(say="Let us be careful, my Lord. She did not see his face. She has told us so herself. And yet, a man may hang on it.",
   hindi="ज़रा ग़ौर कीजिए, माई लॉर्ड। उन्होंने चेहरा नहीं देखा। यह उन्होंने ख़ुद कहा है। और फिर भी, इसी बात पर एक आदमी को फाँसी हो सकती है।",
   as_=["A brilliant defence lawyer, woman, late thirties, low warm voice, calm, precise, quietly devastating, lets silence work", "A senior advocate, woman, forty-five, deep smoky contralto, composed, dignified, persuasive", "A young advocate from Lahore, woman, thirty-two, clear intelligent voice, controlled, sincere, firm"]),
 "narrator_01": dict(say="On the evening of the fourteenth of January, the lights were still on, in an office on the ground floor. By nine o'clock, a man was dead.",
   hindi="चौदह जनवरी की शाम थी। नीचे की मंज़िल के एक दफ़्तर में बत्तियाँ अब भी जल रही थीं। नौ बजे तक, एक आदमी मर चुका था।",
   as_=["An old storyteller, male, seventy, very deep textured voice, intimate, unhurried, wise, close to the microphone", "A documentary narrator, male, fifties, deep velvet baritone, slow, grave, cinematic"]),
 "witness_01": dict(say="I... I live on the second floor. I had come down for the milk. And then I saw someone, going out, very fast.",
   hindi="मैं... मैं दूसरी मंज़िल पर रहती हूँ। दूध लेने नीचे आई थी। और फिर मैंने किसी को देखा, बहुत तेज़ी से बाहर जाते हुए।",
   as_=["A young schoolteacher from Lahore, woman, twenty-eight, soft natural voice, a little nervous, honest, ordinary speech", "A young housewife, gentle breathy voice, unsure, careful with her words"]),
 "witness_02": dict(say="He was my brother. He gave that man everything. Money, trust, a seat at his own table. And this is how he was repaid.",
   hindi="वह मेरा भाई था। उसने उस आदमी को सब कुछ दिया। पैसा, भरोसा, अपने घर में जगह। और उसका यह सिला मिला।",
   as_=["A grieving shopkeeper, male, forty-five, thick rough low voice, bitter, holding back anger", "A tired older brother, male, late forties, hoarse heavy voice, wounded, speaks slowly", "A cloth merchant from Lahore, male, fifty, coarse chest voice, blunt, sorrowful"]),
 "witness_03": dict(say="There were two incised wounds. The second one was fatal. In my opinion, death followed within minutes.",
   hindi="दो गहरे ज़ख़्म थे। दूसरा जानलेवा था। मेरी राय में, कुछ ही मिनटों में मौत हो गई।",
   as_=["A forensic doctor, male, fifty-five, dry precise voice, clinical, detached, patient", "A medical professor, male, sixty, thin measured voice, matter-of-fact"]),
 "witness_04": dict(say="I reached the spot at nine fifteen, sir. I prepared the site plan, and I recovered the knife. Everything was done according to law.",
   hindi="मैं सवा नौ बजे मौक़े पर पहुँचा, जनाब। नक़्शा मौक़ा तैयार किया, और छुरी बरामद की। सब कुछ क़ानून के मुताबिक़ हुआ।",
   as_=["A stout police inspector from Punjab, male, fifty, thick rough low voice, flat official manner, guarded", "An old police officer, male, fifty-five, hoarse deep voice, tired, formal, slightly irritated", "A police inspector, male, forty-eight, heavy blunt voice, quick official speech"]),
 "witness_05": dict(say="He is a regular customer, sir. He came at about half past eight, for his mother's medicine. I remember, because the shop was empty.",
   hindi="वह हमारे पुराने ग्राहक हैं, जनाब। साढ़े आठ के क़रीब अपनी माँ की दवा लेने आए थे। मुझे याद है, दुकान ख़ाली थी।",
   as_=["A friendly pharmacist, male, thirty-five, light pleasant voice, helpful, slightly nervous", "A neighbourhood shopkeeper, male, forty, easy cheerful voice, ordinary conversational speech"]),
 "accused_01": dict(say="I did not kill him, my lord. I owed him money. I was ashamed of it. But I did not kill him.",
   hindi="मैंने उन्हें नहीं मारा, जनाब। मुझ पर उनका क़र्ज़ था। मैं शर्मिंदा था। मगर मैंने उन्हें नहीं मारा।",
   as_=["A tired man, thirty-four, quiet hoarse middle voice, exhausted, sincere, speaks low", "A young working man from Lahore, male, thirty, low soft voice, frightened but steady, honest", "A worried man, male, thirty-six, husky quiet voice, ashamed, plain speech"]),
 "clerk_01": dict(say="All persons having business before this Honourable Court, draw near, and be heard! The Court is in session!",
   hindi="सब हाज़िर हों! अदालत की कार्रवाई शुरू होती है! मुक़दमा नंबर दो सौ सैंतालीस, सरकार बनाम अहमद ख़ान!",
   as_=["A court crier, male, fifty, loud ringing voice, ceremonial, calls across a large hall", "A court attendant, male, forty-five, strong clear carrying voice, formal announcement"]),
}

# A description that asks for a Pakistani accent does not give one in English (first audition: 4 voices of 22 heard as South
# Asian). A voice born speaking Hindi and then given an English line keeps it (13 of 22). So every voice is born that way.
jobs = []
for seed in (7, 23, 41):
    for part, p in PARTS.items():
        if ONLY and part not in ONLY: continue
        for k, desc in enumerate(p["as_"]):
            jobs += [(part, f"hi{k}s{seed}", desc, p["hindi"], None, "hi", seed), (part, f"x{k}s{seed}", None, p["say"], f"hi{k}s{seed}", "en", seed)]
def folder(part): d = f"{OUT}/{part}"; os.makedirs(d, exist_ok=True); return d

S = open(f"{OUT}/made.jsonl", "w", encoding="utf-8")
def put(**k): S.write(json.dumps(k, ensure_ascii=False) + "\n"); S.flush(); log({a: (round(b, 1) if isinstance(b, float) else b) for a, b in k.items() if a != "text"})

from voxcpm import VoxCPM
model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False, device=DEV); RATE = model.tts_model.sample_rate; log("VoxCPM2 loaded", RATE)
def speak(text, direction, ref, path, seed):
    torch.manual_seed(seed); np.random.seed(seed); t = time.time()
    wav = model.generate(text=(f"({direction})" if direction else "") + text, reference_wav_path=ref, cfg_value=2.0, inference_timesteps=10 if CUDA else 8)
    sf.write(path, np.asarray(wav, dtype=np.float32), RATE); return time.time() - t
def left(): return HOURS * 3600 - (time.time() - T0)
for part, tag, desc, text, ref, lang, seed in jobs:
    if left() < 300: log("time is up"); break
    path = f"{folder(part)}/{tag}.wav"; source = f"{folder(part)}/{ref}.wav" if ref else None
    if source and not os.path.exists(source): continue
    try: s = speak(text, desc, source, path, seed); put(who="voxcpm2", part=part, id=tag, text=text, render=s, described=desc, lang=lang)
    except Exception: traceback.print_exc()
log("done")
