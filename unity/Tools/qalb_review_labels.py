"""Machine review of the Urdu UI labels in gen_urdu_labels.PAIRS by the local Qalb Urdu model (Ollama). Advisory only:
suggestions are applied by hand and the wording still needs a native speaker. Needs:
  ollama pull hf.co/mradermacher/Qalb-1.0-8B-Instruct-GGUF:Q4_K_M
Run:  PYTHONIOENCODING=utf-8 python unity/Tools/qalb_review_labels.py
"""
import ast, json, os, re, sys, urllib.request

MODEL = "hf.co/mradermacher/Qalb-1.0-8B-Instruct-GGUF:Q4_K_M"
source = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_urdu_labels.py"), encoding="utf-8").read()
pairs = ast.literal_eval(re.search(r"PAIRS = (\{.*?\n\})", source, re.S).group(1))

PROMPT = """You are reviewing Urdu UI text for a Pakistani High Court courtroom training app.
English: "{en}"
Current Urdu: "{ur}"
Is the Urdu correct, natural and appropriately formal for a Pakistani court setting?
Reply ONLY with JSON: {{"ok": true or false, "suggestion": "<better Urdu, or the same text if ok>", "reason": "<short reason in English>"}}"""

results = []
for en, ur in pairs.items():
    body = json.dumps({"model": MODEL, "prompt": PROMPT.format(en=en, ur=ur), "stream": False, "format": "json",
                       "options": {"temperature": 0}}).encode()
    request = urllib.request.Request("http://localhost:11434/api/generate", body, {"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(request, timeout=300).read())["response"]
    try: verdict = json.loads(reply)
    except ValueError: verdict = {"ok": None, "suggestion": "", "reason": reply[:200]}
    results.append({"en": en, "ur": ur, **verdict})
    print(json.dumps(results[-1], ensure_ascii=False), flush=True)

json.dump(results, open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "urdu_label_review.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
