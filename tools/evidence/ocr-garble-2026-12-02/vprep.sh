#!/bin/bash
# vprep.sh DOC : turn the DOC's Qwen3-VL draft into an editable reading file (.artifacts/recrawl-queue/specs/
# read-DOC.unpinned.txt, never overwriting one), render its pages (150 dpi) to .artifacts/ocr-garble-2026-12-02/renders/,
# and print the draft. The draft is NOT a reading: every page must be read against its render and corrected
# (HANDOFF.md, "the VLM drafts"). The drafts are in /mnt/e/nizam-data/ocr/kaggle/out-vlmeasy1/out/<doc>/vlm.json.
cd /mnt/e/Nizam_e_Qanoon; export PYTHONPATH=.
T=tools/evidence/ocr-garble-2026-12-02
.venv/bin/python $T/vlm2read.py /mnt/e/nizam-data/ocr/kaggle/out-vlmeasy1/out $1 >/dev/null
.venv/bin/python $T/render.py $1 150 >/dev/null
cat .artifacts/recrawl-queue/specs/read-$1.unpinned.txt
