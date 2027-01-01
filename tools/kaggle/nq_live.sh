#!/bin/bash
# nq_live.sh push|status|log|raw|url|delete : Nomosphere + writer on Qwen4 via Kaggle (D-333), on account KG_ACCOUNT (default 9).
# Tokens are read from C:/Users/bilaa/.kaggleN files only and never printed; the tunnel token lives in ~/.nq/ (Windows home).
set -euo pipefail
export KAGGLE_CONFIG_DIR=/mnt/c/Users/bilaa/.kaggle${KG_ACCOUNT:-9}
export KAGGLE_USERNAME=$(tr -d ' \r\n' < $KAGGLE_CONFIG_DIR/username)
export KAGGLE_API_TOKEN=$(cat $KAGGLE_CONFIG_DIR/access_token)
export KAGGLE_CLI=/mnt/e/nizam-data/kaggle-venv/bin/kaggle
K=$KAGGLE_USERNAME/nq-courtroom-qwen4
A=${KG_ACCOUNT:-9}
# one token file per account: two sessions can run at once (D-336: answers on one, the courtroom on another)
CONN=/mnt/c/Users/bilaa/.nq/kaggle_tunnel_connection$([ "$A" = 9 ] || echo "-acc$A").json
cd /mnt/e/Nizam_e_Qanoon/ml/courtroom_corpus/kaggle/live_backend
case "$1" in
  # NQ_NO_LORA=1: an account without nizam-writer-lora serves the base writer (the courtroom adapter may still be held)
  # D-451: an account that holds nq-llama-server starts with the kept build, about 7 minutes instead of 45 (NQ_KEPT_SERVER=0 builds)
  push) if [ -z "${NQ_KEPT_SERVER:-}" ] && $KAGGLE_CLI datasets status $KAGGLE_USERNAME/nq-llama-server 2>/dev/null | grep -q ready; then export NQ_KEPT_SERVER=1; fi
    python3 launch_live_qwen4.py --kernel $K --connection-file $CONN --timeout-seconds ${NQ_TIMEOUT:-21600} ${NQ_NO_LORA:+--no-lora} --launch ;;
  # once per account: the kept build as a private dataset
  serverput) D=$(mktemp -d); cp /mnt/e/nizam-data/models/llama-server-t4/llama-server-t4.bin $D/
    printf '{"title":"nq-llama-server","id":"%s/nq-llama-server","licenses":[{"name":"MIT"}]}' $KAGGLE_USERNAME > $D/dataset-metadata.json
    $KAGGLE_CLI datasets create -p $D ;;
  status) $KAGGLE_CLI kernels status $K ;;
  log) $KAGGLE_CLI kernels logs $K 2>/dev/null | grep -oE "NQ_[A-Z_]+=[^ \"\\]*" | tail -${2:-5} ;;
  url) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_LIVE_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  stages) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_(STAGE|LIVE_TUNNEL)=[^ \"]*" ;;
  raw) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>&1 | tail -c ${2:-2000} ;;
  delete) $KAGGLE_CLI kernels delete $K -y ;;
  # D-394: a bench-only session (NQ_BENCH_ONLY=1) ends by itself; its files (bench_out.jsonl, gpu_clocks.csv, the log)
  output) $KAGGLE_CLI kernels output $K -p $2 --force ;;
  # the GPU retrieval service (D-338): the 8B encoder + reranker, its own kernel and token file
  gpupush) python3 /mnt/e/Nizam_e_Qanoon/tools/kaggle/launch_gpu_retrieval.py --kernel $KAGGLE_USERNAME/nq-gpu-retrieval              --connection-file /mnt/c/Users/bilaa/.nq/gpu_retrieval-acc$A.json --timeout-seconds ${NQ_TIMEOUT:-21600} --launch ;;
  gpustatus) $KAGGLE_CLI kernels status $KAGGLE_USERNAME/nq-gpu-retrieval ;;
  gpustages) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>/dev/null | grep -oE "NQ_(STAGE|GPU_TUNNEL)=[^ \"]*" ;;
  gpuurl) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>/dev/null | grep -oE "NQ_GPU_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  gpuraw) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>&1 | tail -c ${2:-3000} ;;
  gpudelete) $KAGGLE_CLI kernels delete $KAGGLE_USERNAME/nq-gpu-retrieval -y ;;
  # the courtroom's speech recogniser (D-431), Urdu and English: its own kernel and token file; NQ_SPEECH_MODEL names another model
  # D-454: an account that holds nq-llama-server and nq-mio-voice also writes the court's live voice (NQ_SPEECH_VOICE=0: not)
  speechpush) V=; if [ "${NQ_SPEECH_VOICE:-1}" != 0 ] && $KAGGLE_CLI datasets status $KAGGLE_USERNAME/nq-llama-server 2>/dev/null | grep -q ready \
      && $KAGGLE_CLI datasets status $KAGGLE_USERNAME/nq-mio-voice 2>/dev/null | grep -q ready; then V=--voice; fi
    python3 /mnt/e/Nizam_e_Qanoon/tools/kaggle/launch_speech.py --kernel $KAGGLE_USERNAME/nq-speech --connection-file /mnt/c/Users/bilaa/.nq/speech-acc$A.json \
                --timeout-seconds ${NQ_TIMEOUT:-21600} ${NQ_SPEECH_MODEL:+--model $NQ_SPEECH_MODEL} $V --launch ;;
  # once per account: the live voice's model as a private dataset
  voiceput) D=$(mktemp -d); cp /mnt/e/Nizam_e_Qanoon/simulation/service/voice_models/mio/indic-mio-q4_k_m.gguf $D/indic-mio-q4_k_m.gguf.bin
    printf '{"title":"nq-mio-voice","id":"%s/nq-mio-voice","licenses":[{"name":"apache-2.0"}]}' $KAGGLE_USERNAME > $D/dataset-metadata.json
    $KAGGLE_CLI datasets create -p $D ;;
  speechstatus) $KAGGLE_CLI kernels status $KAGGLE_USERNAME/nq-speech ;;
  speechstages) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-speech 2>/dev/null | grep -oE "NQ_(STAGE|VOICE|SPEECH_TUNNEL)=[^ \"]*" ;;
  speechurl) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-speech 2>/dev/null | grep -oE "NQ_SPEECH_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  speechraw) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-speech 2>&1 | tail -c ${2:-3000} ;;
  speechdelete) $KAGGLE_CLI kernels delete $KAGGLE_USERNAME/nq-speech -y ;;
  *) echo "usage: nq_live.sh push|status|log|raw|url|delete" ;;
esac
