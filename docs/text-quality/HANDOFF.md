# Handoff: continuing the garbled-law repair (and what runs beside it)

Written 2 Dec 2026, about 14:00, by Claude, for the agent that continues. Read this whole file, then
`docs/DECISION-LOG.md` D-239 to D-247 (newest first), `CLAUDE.md`, and the memory notes `garble-repair-2026-12-02` and
`priority-finetune-first` if you can see them. Everything below was measured or done in this session; where something is
unverified it says so.

## 0. The two priorities, in the owner's order

1. **MAIN: the fine-tuned writer.** The corpus repair is second (owner, 2 Dec: "main is have model ready after fine-tune").
   When something on the main track needs a decision or a run, do it first.
2. **SECOND: repair the garbled laws.** Laws stay released at all times (D-241): hold a law only for the minutes of its own
   replay, and re-release it in the same run. `repair_doc.sh` stops loudly if a law ends up unreleased.

Owner rulings that bind you (all in the decision log): my hand readings are final and need no second reader (D-247);
fix the garbled laws yourself, do not re-OCR in bulk (a blanket re-OCR was rejected); faded or cut-off words are marked
`[…]` and never guessed; a handwritten mark on a scan is not law; the owner decides any spend (a rented GPU, about
$12–30, is pending: section 8).

## 1. Where things stand (2 Dec 2026, ~14:00)

The problem: 12,434 provisions are misread in 1,505 laws (`docs/text-quality/README.md`, method /2). The repair queue is
the **scanned** pages only (a misprint in a born-digital PDF is the publisher's and stays as printed): 1,289 laws, 5,954
pages at the start.

| | Laws | Notes |
|---|---:|---|
| **Fixed and released** by a hand reading | **8** | 4611, 5286, 7811, 8538, 8624, 6841, 5688, 9345 |
| **Fixed** by linking to the clean consolidated copy (D-029) | **12** | 7248 and 11 more (`record_consolidated_twins.py`) |
| **Read, checked, prototyped, NOT yet recorded** | **9** | `queue/ready-to-record.txt`: 5663 5817 9055 9038 5774 8872 5568 8334 5794 |
| Hand-read, still to do (reliance ≥ 10 citations, current) | 42 | `queue/hand-left.tsv`, most-cited first |
| VLM batch 1, still to check and correct | 135 | `queue/vlm-batch1-left.tsv` (of 144; 9 done) |
| Everything else with scanned misreads, current | 588 | `queue/rest-current.tsv` (3,591 flagged pages) |
| Everything else, not current | 506 | `queue/rest-not-current.tsv` (1,932 flagged pages) |

**Total left to read: 1,271 laws** (42 + 135 + 588 + 506), about 5,000 pages, after the 9 that wait to be recorded.
The 135 VLM-batch laws are short (6 pages or fewer); the 588 current laws include many that are short enough for a
second VLM batch (482 have 6 or fewer flagged pages and reliance under 10).

Every released law's state is in `docs/text-quality/repair-status.csv`. Keep it current (a row per law, how it was
fixed, any words that could not be read).

Corpus audit: **59 of 59 pass** (checked after the last repair run). Released laws: 10,809.

## 2. Jobs that were running when this was written

Check them first (`bash tools/kaggle/kg.sh embedstatus NAME`, `rrstatus NAME`, `pgrep -af`):

| Job | What it is | When it ends / what to do |
|---|---|---|
| **D-238 test** (`evals/wl_test_d238.sh`, restart-safe) | the four search arms (base, within-law, gloss, gloss+within) scored on the **test** split, calibrations frozen on dev; scoring pending pairs on Kaggle main in rounds | Round 4 had 23 pending pairs. When it prints `WLTEST-DONE`, apply `evals/results/within-law-rule-2026-12-01.json` and `dense-gloss-rule-2026-12-01.json` to `evals/results/gate-eval-test-wl-*-2026-12-02.json`. **No replay may run until it ends** (section 6, trap 1). |
| **hard1** (1,376 hard questions) | GPU retrieval for fine-tune data; `rrh1a` (rerank) on Kaggle account 4, then `gpuchain.sh` imports into `/mnt/e/nizam-data/finetune/hard1-import` | copies of the chain scripts are in `tools/finetune/chains/` (edit the scratch path in them). Report survival per family and the hard counts. |
| **tpusmoke4** | TPU memory diagnostic for the fine-tune host | Kaggle account main; queued for hours (the queue rule: delete and re-push while QUEUED). Its result decides TPU or a rented GPU (section 8). |
| **VLM batch 1** | done: 144 laws drafted (449 pages) in `/mnt/e/nizam-data/ocr/kaggle/out-vlmeasy1/out/<doc>/vlm.json` | the drafts are starting text only (section 4). |

If the background processes died with my session, restart: `bash evals/wl_test_d238.sh` (it reuses every round that already
has `scores.npy`); the watcher for tpusmoke4 is `tools/kaggle/kg.sh tpupush tpusmoke4 tpusmoke-20261130 tpu_smoke_kernel.py`
plus a loop on `embedstatus`.

## 3. The lane for one law

All tools are in `tools/evidence/ocr-garble-2026-12-02/`. Run everything in WSL; from Windows use
`wsl bash <script>` (quoting inline `wsl bash -c "..."` with quotes inside fails: write a script file).

**A. A law that has a clean twin** (an as-made Gazette text beside a Pakistan Code consolidated text of the same law):
`twin_candidates.py` lists pairs; add the pair to `REVIEWED_PRINTED_NUMBERS` in `tools/record_consolidated_twins.py` with
the printed number and the evidence; `python tools/record_consolidated_twins.py --only DOC[,DOC] --apply`; then
`python tools/refresh_serving.py` (about 150 s). Without the refresh nothing changes.

**B. A law read from its scan** (the normal case):

1. Render: `render.py DOC 150` (all pages; `crop.py` for a faint region at 250–400 dpi; `mirror.py` for a mirrored scan).
2. **Read every page image yourself.** If you cannot look at page images, **stop**: do not record anything from a VLM draft
   that you did not check against the image.
3. Write `.artifacts/recrawl-queue/specs/read-DOC.unpinned.txt` (the whole law, every printed line in order; format in
   section 4). For a VLM-drafted law, `vprep.sh DOC` writes the draft there to be corrected.
4. `readproto.sh DOC` pins the reading to the extracted blocks and runs a **prototype**: the worker's own dry run with the
   readings in memory, never written. It prints `dry #DOC N prov S7=a->b sec=a->b` and `sections built: [...]`.
   **It must build every printed section, with S7 0, and "footnote words in text: 0".** Fix the reading until it does.
   A section that will not open (a printed "(6)" for "6.", a number with no stop) needs a reviewed override: see
   `edits-8624-structure.json` and `edits-4611-structure.json` (`source_printed_rule_openers`, `source_chapter_opener_blocks`).
5. Copy the reading to `tools/evidence/ocr-garble-2026-12-02/readings/` (so it is committed) and append the law to
   `queue/ready-to-record.txt` as `DOC g <reason>`.
6. **Record in batches**, when no test is running: `bash record_queue.sh`. It runs `readproto.sh` then `repair_doc.sh` for
   each law (hold, retire older patches, record, replay with an approved release change, adjudicate, verifiers, lift the
   hold, census, leakscan), then **one** `after_repair.sh` for the batch: post-replay sequence, law links, **a full judgment
   relink (`--rebuild`, about 1h50m; the audit's A26 fails without it)**, privacy, facets, heading census, golden sets
   (10 builders, 0 problems), GPU embedding top-up on Kaggle, audit.
7. Confirm: the law shows `released`, `./nz audit` is 59/59, then append rows to `repair-status.csv`, commit and push.

## 4. How to read a page (the conventions)

A reading file is `DOC <n>` then per page `=== pN`, a note line starting `| set aside:`, then the page's printed text.

- **Set aside** (named in the page note, never in the text): running heads, folios, mastheads, imprints, "Price: ...",
  the Gazette's own `PART I` division, margin citations ("26 Geo. 5, c. 2."), stamps, pen marks, and the **footnotes** of
  code books (`footnotes_out.py` moves them into the note). Footnote *markers* stay as printed ("2[Sind]", "3(1)").
- **Margin notes become the section's heading**, word for word, as the consolidated texts print it:
  `5. Duties of Courts.—(1) A Court shall ...` (D-242). A margin note repeating a defined word beside a definition is set aside.
- **Another instrument on the same page** (the end of the previous Ordinance, the start of the next Order in a Gazette
  issue): set aside and named in the page note; only this law's words are read.
- **Handwriting is not law.** A handwritten "Repealed by ...", a hand-drawn strike through, a handwritten margin amendment: not
  read into the text; the printed words are read as printed; the note goes in the page note and the law goes on
  `queue/status-checks.txt` for a verified status or amendment check (do not assert status from memory: delegate to
  `legal-source-scout`).
- **As printed**: the Gazette's own misprints and wrong numerals stay ("costing trade", "full dicharge", a duplicated "(iii)",
  an absent rule 30). Say so in the page note.
- **Faded or lost words**: `[…]`, never guessed (a search snippet is a lead, not a reading). **A missing source page** is
  declared, not bridged: the General Clauses Act 1956 lacks Gazette page 561 (ss.3-4); set aside the orphan lines so they
  do not run into the previous provision.
- **Unnumbered group headings** that share a block with a section's text ("POWERS AND FUNCTIONARIES", "MISCELLANEOUS"): set
  aside so they do not run on as that section's last words.
- **Tables and schedules**: read row by row, cells in column order; forms line by line.
- **Numerals**: the old face prints `1` like `I` and `(1)` like `(r)`; check the image, never accept the draft's `(r)`, `I.`, `II.`.

**The VLM drafts** (`/mnt/e/nizam-data/ocr/kaggle/out-vlmeasy1/out`, Qwen3-VL-8B) agree with the current text on about 85% of
words and **fix most garbles, but also**: drop printed lines, duplicate or scramble sub-items, mislabel the page's own text
as a side note, mix in another law printed on the page, and **invent text** (it wrote "Reported by M. P. Patel (16th June,
1937)" on a page that carries a handwritten note instead). So: every page, against the image, every time.

## 5. What was done, per law (for the pattern)

`repair-status.csv` has the rows. The corrections the draft needed on the nine laws prototyped but not recorded:
5663 numbering and margin headings; 5817 a Gazette misprint kept (s.8(c)); 9055 s.4(2) scrambled, another Ordinance's end on
p.1; 9038 sections 3 → 9; 5774 last page's signatures dropped; 8872 two instruments on one scan; 5568 an invented line;
8334 s.7(a)(iii) scrambled; 5794 handwritten amendments on the scan, schedule names and case numbers checked.

## 6. Traps found (each cost time)

1. **A replay changes the corpus under a measurement.** The D-238 test saw 2,118 new passages to score in one round after
   my replays. `record_queue.sh` refuses while the test runs. Reading and prototyping are read-only and always safe.
2. **A twin link does nothing until `refresh_serving.py`.**
3. **The judgment linker must run `--rebuild`** after replays (A26). The incremental run says "judgments to link: 0" and leaves
   863 links pointing at retired provisions.
4. **A replay re-materialises multi-instrument documents** (4497, the National Accountability Ordinance), giving their
   provisions new ids: any packet or training prompt built before is stale (CITATION_DRIFT). Build training packets only
   after the corpus settles. Measured 2 Dec: step 2 of `post_replay_sequence.sh` re-materialises 29 documents on every run,
   and 151 of the 4,837 training prompts built so far (3.1%: v1 62, v3gpu 57, v3 21, lw1 11) cite one of them, so each
   batch would make about 3% of the packets fail grading. Grade a generation chunk right after it is fetched, and do not
   replay between fetching a chunk and grading it.
5. **Structural keys must also be nested under `evidence.structural_overrides`** in a patch (`proto.py` does it;
   `record_curation_patch.py` does it when recording). Without them a set-aside silently does nothing.
6. **An older curation patch on a re-read block makes the replay fail "matched 0 blocks"**: `retire_before.py` retires the
   law's older patches first (the whole-law reading re-states every page and set-aside).
7. **blockfix refuses a block under 12 characters**: `merge_edits.py` joins it to its neighbour (only for the
   hand-edit route used on 4611; the whole-law route does not need it).
8. **A shell loop that reads its input from a file must give the commands inside `< /dev/null`**, or the first command eats
   the list (it ate my queue once). `record_queue.sh` does this.
9. **Do not name a script `queue.py`** (it shadows Python's `queue` module). **`bash -c "..."` with quotes inside fails
   from PowerShell**: write a script file and call `wsl bash <file>`. The Bash tool mangles `/mnt/...` paths.
10. `nz audit` takes several minutes; run it in the background.
11. Do not overwrite `nizam/retrieval/gate_calibration.json` with a one-mode `gate_fit` output: it replaces the whole file.
    See how `gpu-nf4` was installed (D-182, D-175: `git log -S 'gpu-nf4' -- nizam/retrieval/gate_calibration.json`).

## 7. Never commit; never expose

Never commit: `.mcp.json`, `*.orig`, `rel_docs.json`, `apps/mobile/test/failures/*`, `.artifacts/urdu-sources-2026-11-11.md`,
`.claude/settings.local.json`, `evals/results/fused-*.json`, `evals/results/citations-2026-11-24.json`,
`evals/golden/review/assembly-additions-dev-2026-11-20.json`, the large `evals/results/gate-features-*.json` and
`gate-calibration-reach-merge-*.json`, `docs/text-quality/garble-units.csv` (regenerated by `tools/text_quality.py`).
Never print Kaggle tokens (`C:/Users/bilaa/.kaggleN/access_token`). Kaggle datasets must be private (`kg.sh dsup` checks).
Never put the owner's name, email or project in an external request. Supreme Court text never enters a training set
(`ai-train=no`). Never assert prices or the status of a Pakistani law from memory: delegate (`vendor-verifier`,
`legal-source-scout`). The Kaggle queue rule (owner): queue one job, if it stays QUEUED delete it, wait a minute and retry
(`embeddelete`, `rrdelete`, `ocrdelete`). Log every decision as the next `D-NNN` in `docs/DECISION-LOG.md`, newest first,
never rewriting an old entry. Push from PowerShell: `git push -q origin corpus/l2-tooling-and-quality; git push -q origin
corpus/l2-tooling-and-quality:main`.

## 8. The main track, in order

1. **D-238 test** (section 2): when it finishes, apply the two rules written before any score and log the decision. If
   adopted, install the arm's calibration carefully (trap 11), switch `WITHIN_LAW` (`nizam/retrieval/within_law.py`) and/or
   `NIZAM_DENSE_GLOSS`, and log it. If not, they stay off.
2. **Policy /7 is adopted** (D-243); T0's hyphen fix is in. Training export (`tools/finetune/full_export.py`) now leaves out
   prompts whose seed provision is misread (D-244).
3. **Training host**: `tpusmoke3` ran out of memory at 1,024 tokens; `tpusmoke4` lists what is replicated. If the TPU cannot
   fit, the plan's fallback is a rented GPU: RunPod Community H100 PCIe $1.99/hour, H100 SXM $2.69, per second, prepaid
   from $10 (read 2 Dec by `vendor-verifier`; Vast.ai and Colab prices were not readable). The plan's 6–15 GPU-hours cost
   about $12–30. **Ask the owner before spending.**
4. **Then**: settle retrieval, rebuild packets through the final GPU search (corpus settled first), `full_export.py`, the
   writer fine-tune round R1 (`docs/FINETUNE-PLAN.md`), evaluate tuned against base (test read once).
5. Open items the owner must act on: the lawyer and Urdu review sheets need sending; a marriage-age case belongs in the next golden set.

## 9. Checks you can run to trust your own work

`readproto.sh DOC` (sections, S7, footnote leaks) before recording; `census.py DOC` (section run against its numbering);
`./nz audit` (59/59) after; `python tools/text_quality.py` re-scores the whole corpus (about 10 minutes) and
`scan_pages.py` classifies pages as scan or born-digital; re-run them after a large batch to watch the count fall.
`docs/text-quality/README.md` explains the score. Unit tests: `.venv/bin/python -m pytest -q -o addopts= tests/ -k generation`
(223 pass).

## 10. Not done, and honestly not verified

- The 8 hand-read laws and the 9 prototyped ones rest on one reading each (owner's ruling: final).
- The General Clauses Act 1956 still needs its dated refetch and a `source_incompleteness` declaration for the missing page
  (pattern: `tools/evidence/declare-source-incompleteness-1121.sql`).
- Laws on `queue/status-checks.txt` (5688, 5568, 5794) need a verified status or amendment check.
- Born-digital misprints (371 pages) stay as printed; a handful of rare-word false alarms exist in the score.
- Whether the free TPU can train the writer is not known until `tpusmoke4` runs.
