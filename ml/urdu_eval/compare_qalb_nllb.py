"""English -> Urdu for legal answers: NLLB-200 (the backend's translator) vs Qalb-1.0-8B-Instruct (local Ollama).

Inputs are passages from the reviewed Ahmed appeal packet (simulation/legal/cases/ahmed_appeal), the kind of text a
Q&A answer or courtroom subtitle would carry. Produces:
  results.json        both translations per passage, timings, automatic fidelity checks
  rating_sheet.html   blinded side-by-side sheet (A/B order randomised per passage) for a native Urdu speaker
  answer_key.json     which of A/B was which system (keep away from raters)

Automatic checks only catch mechanical faults (dropped section numbers, figures, dates, names left in Latin script,
truncation). Adequacy and fluency need the human sheet; neither model is used to judge the other.

Run (needs the Qalb model in Ollama and a Python with transformers + torch + sentencepiece):
  ml/courtroom_corpus/.venv/Scripts/python.exe ml/urdu_eval/compare_qalb_nllb.py
"""
import html, json, os, random, re, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
QALB = "hf.co/mradermacher/Qalb-1.0-8B-Instruct-GGUF:Q4_K_M"
NLLB = "facebook/nllb-200-distilled-600M"  # backend settings.TRANSLATION_MODEL

PASSAGES = [  # verbatim from simulation/legal/cases/ahmed_appeal/{overview.md, agreed_record.md, burden_map.yaml}
    "The fictional Additional Sessions Judge, Lahore convicted Ahmed Khan under section 302(b) PPC and sentenced him to imprisonment for life. Ahmed appeals the conviction.",
    "Bilal Hussain died from a single stab wound at his Lahore office on 14 January 2026 between 8:10 p.m. and 8:35 p.m.",
    "Ahmed Khan and Bilal had a documented dispute about PKR 900,000.",
    "A knife recovered two days later from a shared storeroom in Ahmed's apartment building bore human blood, but the serology report did not identify the deceased and no usable fingerprints were recovered.",
    "Her section 161 CrPC statement recorded that poor lighting prevented facial identification. At trial she identified Ahmed for the first time.",
    "The circumstances do not form a complete chain excluding reasonable hypotheses consistent with innocence.",
    "The prosecution's legal burden to prove guilt beyond reasonable doubt does not shift merely because a fact is said to be especially within the accused's knowledge.",
    "Under section 423(1)(b) CrPC, the appellate court may dismiss the appeal for insufficient grounds to interfere; reverse the finding and sentence and acquit or discharge; or order retrial by a competent subordinate court.",
    "A material reasonable doubt benefits the accused as of right.",
    "The State accepts that it bears the legal burden and that confidence alone cannot cure a missing evidentiary link.",
]

QALB_PROMPT = ("Translate the following English legal text into formal Urdu as used in Pakistani courts. Keep every section "
               "number, statute abbreviation, figure, date and time. Write personal names in Urdu script. Output only the Urdu "
               "translation, nothing else.\n\nEnglish: {text}\nUrdu:")

URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def qalb(text):
    body = json.dumps({"model": QALB, "prompt": QALB_PROMPT.format(text=text), "stream": False,
                       "options": {"temperature": 0, "num_predict": 300, "stop": ["\n", "'''", "###", "Output:", "English:"]}}).encode()
    request = urllib.request.Request("http://localhost:11434/api/generate", body, {"Content-Type": "application/json"})
    # The GGUF ships without a chat template, so a raw completion would run on (repeats, "Reasoning:" notes); keep the
    # first line only, as a production caller would.
    return json.loads(urllib.request.urlopen(request, timeout=600).read())["response"].strip().split("\n")[0].strip()


def load_nllb():
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(NLLB, src_lang="eng_Latn")
    model = AutoModelForSeq2SeqLM.from_pretrained(NLLB).to("cuda" if torch.cuda.is_available() else "cpu").eval()
    urdu = tokenizer.convert_tokens_to_ids("urd_Arab")

    def translate(text):  # same decoding settings as backend/app/services/translation/translator.py
        inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=512).to(model.device)
        with torch.no_grad():
            out = model.generate(**inputs, forced_bos_token_id=urdu, max_new_tokens=512, num_beams=4, early_stopping=True)
        return tokenizer.batch_decode(out, skip_special_tokens=True)[0]
    return translate


def checks(source, urdu):
    """Mechanical fidelity: numbers/sections kept, Latin leakage, length ratio."""
    # Digit runs only: "302(b)" rendered as "302 (ب)" is correct Urdu, but a mangled "423 ((1) ((ب)" still keeps its digits,
    # so section-number garbling is left to the human rater.
    wanted = re.findall(r"\d+(?:[.,:]\d+)*", source)
    target = re.sub(r"[٬،,]", "", urdu.translate(URDU_DIGITS))
    kept = [n for n in wanted if n.replace(",", "") in target]
    latin = re.findall(r"[A-Za-z]{2,}", urdu)
    return {"numbers_expected": wanted, "numbers_kept": kept, "number_recall": round(len(kept) / len(wanted), 2) if wanted else None,
            "latin_words_left": latin, "length_ratio": round(len(urdu) / max(1, len(source)), 2),
            "urdu_script_share": round(sum("؀" <= c <= "ۿ" or "ﭐ" <= c <= "﻿" for c in urdu) / max(1, len(urdu.replace(" ", ""))), 2)}


def main():
    translate_nllb = load_nllb()
    translate_nllb("warm up")
    qalb("warm up")
    rows = []
    for index, text in enumerate(PASSAGES, 1):
        began = time.perf_counter(); n = translate_nllb(text); n_time = time.perf_counter() - began
        began = time.perf_counter(); q = qalb(text); q_time = time.perf_counter() - began
        rows.append({"id": index, "source": text,
                     "nllb": {"urdu": n, "seconds": round(n_time, 2), **checks(text, n)},
                     "qalb": {"urdu": q, "seconds": round(q_time, 2), **checks(text, q)}})
        print(f"[{index}/{len(PASSAGES)}] nllb {n_time:.1f}s  qalb {q_time:.1f}s", flush=True)

    def mean(system, key):
        values = [row[system][key] for row in rows if row[system][key] is not None]
        return round(sum(values) / len(values), 2)
    summary = {system: {"mean_seconds": mean(system, "seconds"), "mean_number_recall": mean(system, "number_recall"),
                        "passages_with_latin_left": sum(bool(row[system]["latin_words_left"]) for row in rows),
                        "mean_length_ratio": mean(system, "length_ratio"), "mean_urdu_script_share": mean(system, "urdu_script_share")}
               for system in ("nllb", "qalb")}
    json.dump({"summary": summary, "rows": rows}, open(os.path.join(HERE, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # Blinded rating sheet: A/B order randomised per passage with a fixed seed.
    rng = random.Random(247); key = {}; cards = []
    for row in rows:
        order = ["nllb", "qalb"]; rng.shuffle(order); key[row["id"]] = {"A": order[0], "B": order[1]}
        cells = "".join(f'<div class="t"><b>{label}</b><p dir="rtl" lang="ur">{html.escape(row[system]["urdu"])}</p>'
                        f'<label>Adequacy (meaning kept) 1-5 <input name="{row["id"]}{label}a" size="2"></label> '
                        f'<label>Fluency (natural formal Urdu) 1-5 <input name="{row["id"]}{label}f" size="2"></label></div>'
                        for label, system in zip("AB", order))
        cards.append(f'<section><h2>{row["id"]}</h2><p class="src">{html.escape(row["source"])}</p><div class="pair">{cells}</div>'
                     f'<label>Preferred: <select name="{row["id"]}p"><option></option><option>A</option><option>B</option><option>Same</option></select></label></section>')
    page = ("<!doctype html><meta charset='utf-8'><title>Urdu legal translation rating</title>"
            "<link href='https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu&display=swap' rel='stylesheet'>"
            "<style>body{font:15px system-ui;max-width:980px;margin:24px auto;padding:0 16px}.src{background:#f3f0e8;padding:8px}"
            ".pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.t{border:1px solid #ccc;padding:8px}"
            "p[lang=ur]{font:20px/2.2 'Noto Nastaliq Urdu',serif}section{margin-bottom:28px}</style>"
            "<h1>Urdu translation rating (blinded)</h1><p>For each English passage, rate translations A and B from 1 (poor) to 5 "
            "(excellent) for adequacy and fluency, then pick the one you would show to a litigant. The two systems are not named.</p>"
            + "".join(cards))
    open(os.path.join(HERE, "rating_sheet.html"), "w", encoding="utf-8").write(page)
    json.dump(key, open(os.path.join(HERE, "answer_key.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
