#!/bin/bash
# record_queue.sh : record every law listed in queue/ready-to-record.txt, one after another, then run ONE downstream
# refresh (after_repair.sh) for the whole batch (D-242, HANDOFF.md).
#   queue line: "DOC g REASON ..."  (g = the patch suffix readproto.sh writes; REASON goes into the release-change note)
# For each law: readproto.sh (rebuild spec and patches from the committed reading) -> repair_doc.sh (hold, retire older
# patches, record, replay with an approved release change, adjudicate, verifiers, lift the hold, census, leakscan). It
# stops loudly if a law is not released at the end (owner rule D-241: no law is left held).
# REFUSES while a retrieval measurement is open or a replay is running: a replay changes passages under a test (D-242).
# After the loop, the queue file is moved to queue/recorded-<time>.txt.
cd /mnt/e/Nizam_e_Qanoon; export PYTHONPATH=.
T=tools/evidence/ocr-garble-2026-12-02
if [ "${FORCE:-}" != 1 ] && pgrep -f "wl_test2.sh|wl_test.sh|gate_features.py --split test" >/dev/null; then
  echo "REFUSING: the D-238 test is running (wl_test2.sh). Wait for it, or FORCE=1 if the owner agrees."; exit 1; fi
if pgrep -f "nizam.workers.segment|prs_venv|post_replay_sequence|nizam.workers.chunk" >/dev/null; then
  echo "REFUSING: a replay or post-replay step is running"; exit 1; fi
while read -r D SUF WHY; do
  [ -z "$D" ] && continue
  echo "######## $D"
  bash $T/readproto.sh $D < /dev/null 2>&1 | grep -E "dry|ERROR|sections built"
  bash $T/repair_doc.sh $D $SUF "$WHY; owner 2 Dec 2026: fix the garbled laws, keep them released" < /dev/null 2>&1 | grep -v DataFusion | tail -9
  rc=${PIPESTATUS[0]}
  [ "$rc" = 2 ] && { echo "STOP: $D not released"; exit 2; }
done < $T/queue/ready-to-record.txt
mv $T/queue/ready-to-record.txt $T/queue/recorded-$(date +%H%M).txt
bash $T/after_repair.sh 2>&1 | grep -v DataFusion | tail -40
