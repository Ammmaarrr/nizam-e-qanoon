# The Colab notebook's cells (D-210), as Claude Code places them through the Colab MCP server. Kept here so the
# notebook can be rebuilt exactly. Order: 1 environment, 2 Drive, 3 fetch (tools/colab/fetch_cell.py), 4 launch, 5 status.
#
# Disconnect protection:
#   - training runs as a background process in the Colab machine (nohup), never inside a cell: the MCP server gives up
#     on a cell after 180 s, and a cell's output dies with the browser; the process lives as long as the machine;
#   - its log goes to Drive (nizam-finetune/logs), checkpoints to Drive every NIZAM_SAVE_STEPS (about 30 minutes, set
#     from the measurement), the newest three kept;
#   - after a recycled machine: rerun cells 1-3, then launch "train" again; it resumes from the newest checkpoint.
#   - keep the tab open and the laptop awake (Colab Pro's idle timeout is reported at about 90 minutes).

LAUNCH = r'''
import os, subprocess
MODE = "check"          # "check" (CPU, free) -> "measure" (GPU, ~1-2 units) -> "train" (GPU, resumes from Drive)
os.makedirs("/content/drive/MyDrive/nizam-finetune/logs", exist_ok=True)
log = f"/content/drive/MyDrive/nizam-finetune/logs/{MODE}.log"
env = dict(os.environ, NIZAM_MODE=MODE, PYTHONUNBUFFERED="1")
subprocess.Popen(f"nohup python /content/nizam-finetune/qlora_train.py >> {log} 2>&1 &", shell=True, env=env)
print("launched", MODE, "-> log", log)
'''

STATUS = r'''
import os, json, subprocess, glob
print(subprocess.run("pgrep -af 'qlora_train[.]py' || echo 'not running'", shell=True, capture_output=True,
                     text=True).stdout)
for log in sorted(glob.glob("/content/drive/MyDrive/nizam-finetune/logs/*.log")):
    print("==", log); print(open(log).read()[-1500:])
for r in glob.glob("/content/out-*/results.json") + glob.glob("/content/drive/MyDrive/nizam-finetune/run1/results.json"):
    d = json.load(open(r))
    print("==", r, {k: d.get(k) for k in ("examples", "skipped", "max_tokens", "peak_gib", "projection")},
          d.get("steps", [])[-3:])
'''
