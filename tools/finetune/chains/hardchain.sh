# hard1's questions on the GPU profile (D-236), on account 4 once hard1 has landed
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
S=/mnt/c/Users/bilaa/AppData/Local/Temp/claude/f526ccbdb3725337/466bb25c-46a8-4dfd-b31a-7bb8cec5cb06/scratchpad
st() { KG_ACCOUNT=4 bash tools/kaggle/kg.sh embedstatus hard1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
while true; do s=$(st); case "$s" in COMPLETE) break;; ERROR|CANCEL*) echo "hard1 $s"; exit 1;; esac; sleep 600; done
echo "$(date +%H:%M) hard1 COMPLETE"
KG_ACCOUNT=4 bash tools/kaggle/kg.sh embedfetch hard1 >/dev/null 2>&1
RES=/mnt/e/nizam-data/embed/out-hard1/out/results.json
[ -f $RES ] || { echo "no hard1 results"; exit 1; }
.venv/bin/python tools/finetune/gpu_import.py questions /mnt/e/nizam-data/finetune/hard1 $RES /mnt/e/nizam-data/finetune/hard1-gpu-work
bash $S/gpuchain.sh /mnt/e/nizam-data/finetune/hard1-gpu-work /mnt/e/nizam-data/finetune/hard1 $RES \
     /mnt/e/nizam-data/finetune/hard1-import h1a 4 hard1
