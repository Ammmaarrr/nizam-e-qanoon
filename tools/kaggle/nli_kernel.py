# Kaggle GPU kernel (D-213): the claim-checker comparison (evals/nli_compare.py) on a GPU. The dataset holds
# nli_pairs.json (164 correct and perturbed claims with the law text they cite: statute text and the model's own
# verified claims, no user data) and nli_compare.py itself, run here in scoring mode. Output: out/nli-compare.json.
import glob
import os
import subprocess
import sys

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers", "sentencepiece", "protobuf", "tiktoken"],
               check=False)
pairs = sorted(glob.glob("/kaggle/input/**/nli_pairs.json", recursive=True))[0]
script = sorted(glob.glob("/kaggle/input/**/nli_compare.py", recursive=True))[0]
r = subprocess.run([sys.executable, script, pairs, f"{OUT}/nli-compare.json"], capture_output=True, text=True)
print(r.stdout[-6000:], flush=True)
print(r.stderr[-4000:], flush=True)
