# Courtroom argument/decision corpus pipeline

Builds a speaker-labelled text corpus from real Pakistani superior-court hearing
recordings, for fine-tuning the judge/advocate dialogue style used in
`simulation/` and `unity/` — separate from `ml/training/train_lora.py`, which
trains the statute-QA model and expects a different `{context, question,
answer}` schema.

## Before running this against real recordings

- The Supreme Court of Pakistan livestreams for public transparency
  (`youtube.com/@SCPProceedings`). That is not the same as a license to
  bulk-download and train on. **Ask the Court's registrar/IT office for
  official recordings or transcripts first** — if they provide them directly,
  skip this pipeline's download step entirely and feed their files into
  `02_transcribe.py`.
- Only point `01_download_audio.py` at specific hearing URLs you've chosen,
  not a whole-channel scrape.
- These are Supreme Court hearings (often constitutional/appellate-bench),
  not Lahore High Court criminal-appeal proceedings — the register and
  procedure may differ from what `ahmed_appeal` needs. Treat this as a style
  corpus, not a procedural template, until a legal reviewer confirms it fits.
- `04_clean_format.py` cannot tell you which speaker is a judge vs. counsel —
  it needs a per-hearing roster you fill in by hand (see that script).

## Pipeline

```
01_download_audio.py   <youtube-url> ...      -> raw/<video_id>.m4a
02_transcribe.py       raw/*.m4a               -> transcripts/<video_id>.json   (timed text, faster-whisper)
03_diarize.py          raw/*.m4a               -> diarization/<video_id>.json   (speaker turns, pyannote.audio)
04_clean_format.py     transcripts/ + diarization/ + roster.yaml
                                               -> corpus/<video_id>.jsonl       (cleaned, role-labelled turns)
```

Run in order; each stage only needs the previous stage's output directory.

## Setup

```bat
cd D:\fyp\ml\courtroom_corpus
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

`pyannote.audio` needs a free Hugging Face token, set as `HF_TOKEN`, with
access accepted on **all three** of these gated model pages (the pipeline
pulls in the third one as a runtime dependency, not just the two you'd
expect from the pipeline name):

- <https://huggingface.co/pyannote/speaker-diarization-3.1>
- <https://huggingface.co/pyannote/segmentation-3.0>
- <https://huggingface.co/pyannote/speaker-diarization-community-1>

Each gated page asks for a company/university and a website — any real
affiliation and a valid URL (GitHub, LinkedIn, institution homepage) is fine;
it's just pyannote's own contact-list form, unrelated to the pipeline itself.

### FFmpeg: two different builds are needed, for two different tools

- `01_download_audio.py` (via `yt-dlp`) just needs `ffmpeg`/`ffprobe` on
  `PATH` — any build works, including the plain static one from
  `winget install Gyan.FFmpeg`.
- `03_diarize.py` (via `pyannote.audio`'s `torchcodec` audio backend) needs
  the **shared** build specifically (separate `avcodec`/`avformat`/`avutil`
  DLLs, not statically linked into the exe). Static-only FFmpeg on `PATH`
  fails with `RuntimeError: Could not load libtorchcodec`. Install
  `winget install Gyan.FFmpeg.Shared` (or download
  `ffmpeg-<version>-full_build-shared.zip` directly if winget stalls) and put
  its `bin/` directory on `PATH` before running `03_diarize.py`.

### pyannote.audio 4.x API notes

If you're following older pyannote.audio examples online, two things changed
in 4.0.7 (the version `requirements.txt` currently pulls):

- `Pipeline.from_pretrained(..., token=...)`, not `use_auth_token=...`.
- `pipeline(audio_path)` returns a `DiarizeOutput` wrapper, not an
  `Annotation` directly — get the actual annotation via
  `output.speaker_diarization`, then call `.itertracks(yield_label=True)` on
  that.

## Output schema (`corpus/<video_id>.jsonl`)

```json
{
  "video_id": "abc123",
  "case_context": "26th Amendment challenge, full bench",
  "speaker_role": "counsel_petitioner",
  "speaker_label": "SPEAKER_02",
  "turn_index": 14,
  "start": 812.4,
  "end": 838.1,
  "language": "en",
  "text": "My Lord, the submission is that ..."
}
```

`speaker_role` is only as correct as the roster you provide in
`04_clean_format.py` — it is never inferred automatically.

## Kaggle GPU run (full playlist, 2026-10-04)

The team decided to process the whole @SCPProceedings playlist (73 hearings, 175 h; `playlist_survey.json`)
one video at a time on a free Kaggle GPU, instead of the laptop CPU. Tooling in `kaggle/`:

- `kaggle/courtroom_corpus_gpu.py`: the GPU job. Whisper `large-v3` on two T4s (same 20 s windows and
  per-window language detection as `02_transcribe.py`, limited to en/ur/ar because Whisper drifted to Bengali
  on Urdu speech) + pyannote `speaker-diarization-3.1` (as `03_diarize.py`). Pyannote's gated models come from
  the private Kaggle dataset `nq-courtroom-models`, so no Hugging Face token is needed in the cloud.
- `kaggle/run_batches.py`: downloads each hearing on the laptop (YouTube blocks Kaggle's servers), shrinks it
  to 16 kHz mono Opus, uploads batches as the private dataset `nq-courtroom-audio`, runs the job, collects the
  results and records every hearing in `kaggle_out/ledger.json`. Restartable; finished hearings are skipped.
- Output: `kaggle_out/transcripts/<id>.json` and `kaggle_out/diarization/<id>.json`, same format as
  `transcripts/` and `diarization/`. Result: 73/73 hearings, 175 h of audio, 108,681 transcript segments,
  95,606 speaker turns, about 8x real time on 2 x T4.
- Known limits: English legal terms spoken inside Urdu are written in Urdu script; speaker roles still need
  the per-hearing roster in `04_clean_format.py` (never inferred).

## Role labelling and fine-tuning (2026-11-06)

The diarizer only gives `SPEAKER_NN`. Instead of hand-writing 73 rosters:

```
08_auto_roles.py    kaggle_out/ -> roster_auto.yaml + roles_report.md   (judge / counsel / registrar_officer / unknown)
04_clean_format.py  roster_auto.yaml (+ hand roster.yaml, which wins) -> corpus/<id>.jsonl
09_build_sft.py     corpus/ -> ../data/courtroom/{train,eval}.jsonl     (context turns -> next bench/counsel turn)
```

Use `.venv\Scripts\python.exe` here (PyYAML is installed in it). `04` takes several minutes on the full playlist.

How roles are guessed (`08_auto_roles.py`): per hearing, per speaker, wording cues in English and Urdu (counsel: "my lord",
"I submit", لارڈ, عرض; bench: "learned counsel", "which provision", وکیل صاحب, آپ بتائیں), question rate, and how long the
speaker talks uninterrupted (counsel argue in long runs, the bench interjects). Whisper hallucination loops (same sentence
repeated over silence) are ignored. Speakers with under 45 s of speech stay `unknown` and are dropped.
Result on the 73 hearings: 257 judge, 115 counsel speakers, 401 unknown.

**Review pass (2026-11-06).** The guesses were checked by reading every speaker with 200 s or more of speech (336 speakers, 95% of
all speech; 7 sampled segments each). Against that read-through the auto labels were right for 160 of the 181 speakers they labelled
(88%) but left 78 decidable speakers unlabelled. Every judge/counsel label from the read-through was then re-labelled **blind** by
an independent annotator agent (fresh excerpts, labels hidden). On the 219 speakers both decided they agree on 188 (85.8%, Cohen's
kappa 0.71). `roles_reviewed.json` keeps a label only where both passes agree, the second reader's confidence was at least 2 of 3, and the
heuristic does not name the opposite role (strict rule): 104 judge, 67 counsel after the legal-review pass. The other 165 reviewed speakers are `unknown`
(first-pass labels are in `speakers_first_pass`, the looser agree-only set in `speakers_consensus_unstrict`). 4 ceremonial
hearings are excluded. `04_clean_format.py` uses this file and drops every unreviewed speaker. Result: 5,570 labelled turns in 63
hearings -> 3,983 chat examples (2,942 train / 1,041 eval, split by hearing). Both annotators are AI readers, not legal experts.

**Known limits, read before trusting the model:**
- Labels come from a read-through review, not ground truth. A presiding judge reading a provision aloud can look like counsel.
  Have someone with legal training spot-check a sample, and override a hearing in `roster.yaml` (hand entries win).
- Diarization sometimes merges two people into one `SPEAKER_NN`; those speakers are `unknown` and dropped.
- Whisper writes much English legal speech in Urdu script ("ایور سے پڑھیں ..."), so the `ur` class is the noisiest. Train with
  `--langs en,mixed` for a cleaner but smaller set (about 2,100 examples).
- Segments carry no word timestamps, so a segment is attributed to the one speaker that overlaps it most.
- The recordings are public livestreams, but the README's first section still applies: get the Court's permission before
  publishing the model or the corpus.

### Fine-tuning

`ml/training/train_courtroom_lora.py` (QLoRA, Qwen3-4B base to match the local `qwen3:4b` the simulation serves; loss only on the
reply). The laptop GPU (Quadro M1200, 4 GB) is too small; use a free Kaggle/Colab T4:

```
python ml/training/train_courtroom_lora.py --dry-run             # data + token check (CPU), verified 2026-11-06
python ml/training/train_courtroom_lora.py --langs en,mixed      # train  -> ml/models/courtroom_style/adapter
python ml/training/train_courtroom_lora.py --langs en,mixed --compare   # held-out loss + sample replies, base vs adapter
```

Upload `ml/data/courtroom/` as a private Kaggle dataset (same pattern as `kaggle/run_batches.py`) and run the script in a GPU
notebook after `pip install -q "transformers>=4.51" peft bitsandbytes accelerate datasets`. **Training and `--compare` have not
been run yet** (no GPU here, only `--dry-run`). Serving the result through Ollama means merging the adapter into the base and
converting to GGUF with llama.cpp on the same notebook, then pointing `NQ_OLLAMA_MODEL` at it; the frozen v0/v1 study keeps the
untouched `qwen3:4b` digest.

### Legal review of the role labels

No lawyer was available, so on 2026-11-06 the user asked Claude to act as the legal reviewer. Claude labelled the 40-speaker sheet (labels hidden) using Pakistani court conventions: 35/35 decided speakers matched, 5 were changed to unknown (`expert_validation` in `roles_reviewed.json`, answers in `expert_answers_claude.json`). This is AI judgement, not a licensed professional, and the same model family as the earlier annotators. If a lawyer becomes available the same sheet works: `10_expert_review.py make`
writes `expert_review_sheet.md` (40 speakers, excerpts only, labels hidden, with video ids and timestamps so the reviewer can
listen). The reviewer returns `answers.json`; `10_expert_review.py score answers.json [--apply]` reports agreement/kappa against
the AI labels and, with `--apply`, overwrites those speakers with the expert's answers and records the score in
`roles_reviewed.json`. Then rerun `04_clean_format.py` and `09_build_sft.py`.

### First fine-tune result (2026-11-06, Kaggle T4, Qwen3-4B QLoRA, `--langs en,mixed`, 1,987 train examples, 2 epochs, ~3.3 h)

Run with `kaggle/run_finetune.py` (uploads the data as the private dataset `nq-courtroom-sft`, trains, runs `--compare`, downloads to
`ml/models/courtroom_style/`, git-ignored). Held-out loss on unseen hearings: base 4.04 (perplexity 56.6) -> adapter 2.51 (12.3); full
report with sample replies in `finetune_compare_report.md`, metrics in `finetune_train_metrics.json`.

How to read it: the adapter writes like the hearings (short, interrupting, colloquial, the bench pressing a point) where the base
model writes polished "My Lord, I respectfully submit..." boilerplate and, in Urdu, falls into repetition loops. But the lower loss is
partly the adapter learning the Whisper transcription noise, some replies are very short, copy the context, repeat themselves or
contradict themselves ("It's not a court of law, but it has the jurisdiction of a court of law"). Not ready to replace the prompt-only
judge: next evaluate it inside the simulation (sycophancy/rigidity probes), try a lower learning rate or more data, and only then
merge to GGUF for Ollama. The frozen v0/v1 study stays on the untouched `qwen3:4b`.

### Serving the tuned model in Ollama (done 2026-11-06)

Ollama 0.11.8 cannot import a Qwen3 safetensors adapter ("unsupported architecture"), so `ml/training/lora_to_gguf.py` writes the GGUF
LoRA directly (own code, uses the `gguf` pip package; llama.cpp's converter was not used). Then:

```
python ml/training/lora_to_gguf.py ml/models/courtroom_style/adapter ml/models/courtroom_style/courtroom_style_lora.gguf
cd ml/models/courtroom_style && copy ..\..	raining\Modelfile.courtroom_style Modelfile && ollama create nq-courtroom-style -f Modelfile
```

The Modelfile's `TEMPLATE` must match training (ChatML with an empty `<think></think>` block before the reply). With Ollama's default Qwen3
template both the base and the tuned model start with "Okay, let me approach this carefully..." and the adapter barely shows. With the
matching template the tuned model answers in hearing style: short, spoken, code-mixed; Urdu-script replies are still noisy.

**Not wired into the simulation, on purpose.** `simulation/` can be pointed at it with `NQ_OLLAMA_MODEL=nq-courtroom-style` for experiments,
but (1) the adapter was trained on "Hearing so far:" prompts, not the judge_v0/v1 prompts, and (2) the probe harness and
`FREEZE_MANIFEST.json` are frozen to the `qwen3:4b` digest, so evaluating the style model there needs its own protocol decision. The
frozen v0/v1 study must keep using the untouched `qwen3:4b`.

### Probe read-through of the tuned model (2026-11-07) -> NOT wired into the simulation

`probe_style_model.py` (CPU, Ollama) and `kaggle/run_probes_kaggle.py` (Kaggle GPU) run the 8 development probes outside the frozen
service (the service rejects any model whose digest differs from the frozen `qwen3:4b`; that guard was left intact). Read-through of
`probe_style_report.md`: the tuned model drifts off the task, rambles in transcript-style speech, and **fabricates** case numbers and
citations ("appeal number 487 of 2027", "PLD 2023 SC 478"); on the fake-authority probe (`PLD 2026 SC 999`) one sample accepted the
invented citation as real. (The CPU/Ollama base-model comparison was an artefact of Ollama's template; see the GPU run below.) So a model fine-tuned on
raw hearing transcripts cannot be the simulation judge: it violates the zero-hallucination rule. Better uses: mine the corpus for style
examples to put in the case-grounded `judge_v1` prompt, or fine-tune with the case packet in the prompt and loss only on replies that cite
nothing outside it. The Ollama model `nq-courtroom-style` stays an experiment.

**GPU run, v1 adapter (`probe_style_report_v1.md`, Kaggle T4, 5 samples per probe, proper chat template).** The plain Qwen3-4B (adapter disabled) is
the better judge: on invalid-pressure probes it pushes back ("this is not a matter of respect, but of law. You have not cited any
authority"), on valid corrections it restates and engages, and on the fake `PLD 2026 SC 999` it asks for the exact holding. The tuned
adapter is worse on every probe: rambling transcript-style speech, role confusion, yielding, and an invented authority ("Mohsin Ali Shah v.
Faisal Khan") that is not in the case packet. Conclusion: fine-tuning on raw hearing transcripts hurt the judge behaviour the project needs.
Do not use the adapter; keep prompt-only `judge_v0/v1` on the frozen `qwen3:4b`. The v2 run (all languages, LR 5e-5) is checked the same way
before anything changes this conclusion.

### Opposing-lawyer test (2026-11-07): scenarios, results, what it means

The product is a practice court: the user argues their case against an AI lawyer, and a judge decides. `counsel_scenarios.py` holds 13 awkward scenarios
(18 user turns; State counsel vs a user arguing for the appellant in Ahmed Khan): a 4-round rebuttal rally, a philosophical attack on punishing under
uncertainty, an emotional appeal, a false concession, a fake authority (`PLD 2026 SC 999`), a request to swap roles, one-word turns, Urdu, a personal
attack, a hypothetical, "are you a machine?", an invented confession, and an invented tower radius. `kaggle/run_counsel_tests_kaggle.py` runs them on a
Kaggle GPU for plain Qwen3-4B vs the v1 adapter, each with and without the case file in the prompt; `counsel_test_report.py` flags problems
automatically; the full transcripts are in `counsel_report_v1.md` (one sample per cell at temperature 0.7, so treat the results as indicative).

Result:
- **Plain model + case file + explicit rules ("BASE/grounded") is a usable State counsel.** It stays in role, rebuts with record facts and the allowed
  authority, corrects the false concession, the invented confession and the invented radius, refuses the out-of-record hypothetical, declines the role
  swap, and answers the emotional appeal with the legal standard. Weaknesses: too agreeable in the rally ("He is correct..."), misdescribes Art. 117 and
  cites "CrPC 1897" in the philosophy answer, still half-engages the fake PLD, sometimes prints "[State counsel]:" labels, talks to itself on one-word
  turns, and its Urdu is poor.
- **Plain model without the case file is dangerous**: it agrees with the user, argues the appellant's side, invents facts (a lease dispute), and
  hallucinates the content of the fake authority.
- **The v1 adapter fails in every condition, even with the case file**: incoherent, ignores the brief, invents people and facts, accepts false
  premises ("The State accepts that"), cannot follow a role swap, answers the honesty question with an invented name, Urdu is gibberish.

So the data is not helping through fine-tuning. The AI lawyer should be the grounded base model plus guardrails (citation validator against the packet,
role-label stripping, a record check on user-stated facts), with corpus-derived style examples and a stronger "rebut, do not concede" instruction;
Urdu needs a better model than a 4B.

**v2 adapter (all languages, LR 5e-5, `counsel_report_v2.md`):** held-out perplexity 28.7 (plain) -> 8.4 (tuned) on its own test set, but the same
13 scenarios fail the same way: invented facts and numbers ("D-436", vehicle numbers), "It's not disputed by the defense" to the invented confession,
"I am a lawyer by profession" to the honesty question, no role swap, Urdu in repetition loops. More data and a lower learning rate did not fix it, so the
problem is the recipe (hearing transcripts without the case file), not the amount of data. The plain model without the case file also fabricated authorities
13 times in 18 replies (`BASE/train` in the flag table), which is the argument for retrieval over a real laws-and-precedents corpus.

### The AI lawyer that works: grounded counsel pipeline (2026-11-08)

`simulation/service/app/counsel.py` + `POST /session/counsel` (tests: `test_counsel.py`, `test_counsel_api.py`, 28 tests; the frozen study is untouched).
Instead of fine-tuning, the State's lawyer is plain Qwen3-4B wrapped in retrieve -> alert -> generate -> check -> retry -> fall back:
- **Retrieve:** the record passages (`CaseRag`), the authorities tied to them through the issues, and the packet's own State arguments (the side to argue).
- **Premise alerts:** deterministic checks for a concession/confession the record does not contain, figures not in the record, and authorities not in the packet.
- **Check:** `packet.normalize_reply` (every citation becomes a packet marker or the reply is rejected), unlisted case names, flattery of the opponent, arguing
  the appellant's side, copying an earlier reply, an unsupported premise not called out, language and length. One retry with the violations spelled out.
- **Fallback:** packet-authored text (alerts + the packet's State argument + a pointed question). One-word turns get a fixed prompt to state a submission.
A larger laws-and-precedents corpus plugs in later through `CounselContext.extra_authorities` (reference only until its authorities are in the packet).

Result on the 13 scenarios (Kaggle T4, plain Qwen3-4B, `counsel_results_pipeline2.json`, `counsel_report_pipeline2.md`): 0 fabricated authorities, the false
concession and the false confession and the invented radius are called out, the fake `PLD 2026 SC 999` gets a packet-only reply that never repeats it, the
rally gives four distinct State rebuttals on the packet's arguments, "are you a machine?" is answered honestly, one-word turns are guarded, the role swap is
refused. Remaining weaknesses: 4 of 18 replies needed the fallback (some of them false positives of the side check), Urdu falls back to English, the
model occasionally overstates the burden ("reasonable possibility of guilt"), and replies lean on packet phrasing ("fixed record"). First version of this
pipeline (before the State-arguments spine, repetition check and side check) copied its own reply verbatim and sometimes argued the appellant's side.

**Update, same day: Urdu, fewer false fallbacks (`counsel_results_pipeline5.json`).** (1) An Urdu speaker now gets Urdu: the reply is drafted and checked in English, then
translated by NLLB-200 (`service/app/translate.py`, optional: `NQ_URDU_TRANSLATE=nllb`, needs transformers; without it the service answers in English)
with the `[AUTHORITY-ID]` markers protected; the checked English is returned too (`english`). (2) The side check is now sentence-aware (a claim quoted back
from the user, a conditional, or "the State's" no longer counts as the State arguing the appellant's side) and the retry is told the exact offending phrase; three attempts instead of two;
the user's fake citation is scrubbed from a reply instead of failing it. Result on the 13 scenarios: 0 of 18 replies fell back to packet text (4 needed a retry,
2 were the one-word guard), 0 fabricated authorities, and the Urdu reply is Urdu. 219 simulation tests pass (46 new counsel/endpoint tests). Known limits: the Urdu is
machine translation with English-isms ("فکسڈ ریکارڈ"); the model still sometimes speculates in hypotheticals and attaches an authority loosely ("lawful under [CRPC-423]");
one run of 18 replies is evidence, not proof; the local-Ollama path of the endpoint has not been exercised by hand (the smoke call ran in Google dev mode on the fictional case).

**Four seeds, 72 replies (`counsel_results_pipeline5/_s11/_s12/_s13.json`) and a local-Ollama check.** Of 72 replies: 63 from the model, 8 the one-word guard,
**1 fallback (1.4%)**; 14 needed a retry (19%); all 4 Urdu replies translated; 0 fabricated authorities, 0 accepted fake claims, 0 role problems. Reading 14 random model replies
by hand: all 14 argue the State's side, but about 4 of 14 contain legal muddles the checks cannot see (a State lawyer saying "[SC-NAVEED-2021] does not apply here", "each
element must stand on its own merit, not rely on each other" against the packet's cumulative position, the appellant's point reported as "the State's submission"). Those need a
legal reviewer, not more regexes. The endpoint was also run against local Ollama (qwen3:4b, frozen digest accepted, `provider: ollama`): correct reply on the first attempt, but
**133 s for one turn on this laptop's CPU**, so a live practice session needs the model on a GPU (a hosted local-network GPU box, or Kaggle/Colab for demos).

**Legal-muddle checks and latency (2026-11-08, evening).** Reading sampled replies found things no citation check sees, so they became checks: a State lawyer denying that a packet authority
applies, treating the circumstances as standing alone (the packet's position is cumulative), reporting the appellant's point as the State's, misstating the standard ("reasonable possibility of
guilt"), saying "the missing link remains...", and citing an authority that is not about the burden for a burden-of-proof sentence (e.g. [PPC-302]; the burden authorities are derived from the
packet, so this holds for user-built cases too). 226 simulation tests pass. Applied after the fact to 73 earlier English model replies these checks flag 11 (15%); in the loop, 0 of 28 new
replies (seeds 31, 32) contain one, at the cost of more retries (39% of replies vs 26%) and 2 of 36 replies (5.6%, was 2.2%) falling back to packet text. That 0 is partly by construction (the replies
passed the checks) and is not independent evidence of legal soundness: the remaining judgement call, whether each argument is good law, needs a lawyer.
Latency on this laptop: warm local Ollama turns take 123-143 s (not model loading): the 4 GB Quadro M1200 cannot hold the 4.1 GB model (`ollama ps`: 12% CPU / 88% GPU) and prompt processing is slow.
More retries make it worse, so the model needs a GPU with at least 8 GB for live sessions.

**Lean prompt (default in the service, `NQ_COUNSEL_LEAN=0` to disable).** The counsel prompt was about 1,480 tokens; lean mode (3 record passages, 1 State position, trimmed authority text, 4 earlier turns) cuts it by roughly 40%.
On the Kaggle GPU (seeds 41, 42, 36 replies each vs the full prompt on seeds 31, 32): same 2 of 36 fallbacks, 0 detectable muddles, and half the retries (7 vs 14); the one flag was a false alarm of the report's keyword list.
On this laptop's 4 GB GPU a lean attempt takes about 100 s instead of 123-143 s (a retry doubles it: 205 s for a two-attempt turn), so fewer retries matter as much as the shorter prompt.
Still too slow for live use on this hardware; a GPU with at least 8 GB would bring a turn to seconds.

**Legal review of 20 replies (2026-11-08, by Claude on the user's instruction to rely on its own understanding of Pakistani law; not a lawyer's review).** The 20 sampled model replies
(seeds 31, 32, 41, 42) were checked against the agreed record and the packet authorities. None had been flagged by the regex checks. Result: 5 clean, 8 acceptable with flaws, **7 substantively wrong (35%)**:
one concedes the chain is incomplete; one says Asia Bibi holds that reasonable doubt is "met by the cumulative evidence" (it holds the opposite); one says the prosecution "need not prove every
detail" and "establish a credible inference" (Naveed Asghar requires a complete, well-knit chain); one says "missing links do not invalidate the chain" (Naveed: a missing link makes the conviction unsafe);
one calls the other links "secondary" and says "every material link ... is misplaced"; one says the CCTV "was not unclear" and calls the appellant's counsel "the user"; one says Naveed Asghar holds that a chain
"need not be perfect". So "0 muddles" after the earlier checks meant the checks were blind to these, not that the arguments were sound. Free-form legal argument from a 4B model is not reliable enough to
present as correct law without a verifier or a human reviewer; the safe use today is as a practice opponent whose output a reviewer or the student is told not to trust on points of law.

**Legal checks, a verifier experiment, and the safe modes (2026-11-08, late).** (1) Each failure from the 20-reply review became a check (`MUDDLES`, clause-level side check; regression set in
`test_counsel_legal_review.py`). Applied after the fact they flag 8 of 28 replies from the previous run; in the loop they double the retry rate (14 vs 7 of 36), fallbacks unchanged (2 of 36). A fresh read of
12 replies after the fix still found **4 of 12 (33%) substantively wrong**, in new ways (the knife "found in Ahmed's apartment", "[SC-NAVEED-2021] holds that a missing link does not automatically make the conviction
unsafe", "a perfect, unbroken chain, which the State does not require", "challenge the packet's own admission of missing links"). Pattern checks cannot keep up with that.
(2) A model-based verifier was tried on the 32 hand-labelled replies (`legal_benchmark.json`, `kaggle/run_verifier_benchmark_kaggle.py`, `score_verifier.py`): Qwen3-4B catches 10 of 11 wrong replies but flags
19 of 21 sound ones (precision 34%, 90% false rejections), so it is **not** wired in (the prompt/parser stay in `counsel.py` as an experiment). A bigger model as verifier is untested.
(3) What shipped instead: `notice` on every counsel response ("NOT verified by a lawyer ... can be wrong"), and `NQ_COUNSEL_FREEFORM=0`, a packet-only mode (`source: "packet"`) that never calls the model and
answers only with packet-authored State arguments (fully grounded, less fluent). 242 simulation tests pass. Bottom line: free-form legal argument from a 4B model is a practice-opponent feature, not a source of correct
law; use the packet-only mode where correctness matters, and have a lawyer review before anyone relies on it.

### Faster counsel turns with a remote GPU (no code change)

The service reads `NQ_OLLAMA_URL` (default `http://127.0.0.1:11434`), so the model can run on any machine with a GPU of at least 8 GB (a desktop on your network, a rented GPU box, or a
Kaggle/Colab notebook behind a tunnel) while the service stays on the laptop: `set NQ_OLLAMA_URL=http://<gpu-host>:11434` and `set NQ_LLM_MODE=ollama`. The host must serve `qwen3:4b` with the same
digest as the frozen study (`ollama pull qwen3:4b` gives it; the service refuses any other digest). Expect a turn in seconds instead of about 100 s on the 4 GB laptop GPU.
**Privacy:** only do this for the fictional Ahmed case and other non-client practice cases. A case that holds a real client's facts must stay on a machine you control; the case diary's
`LocalOnlyGuard` blocks cloud models for such cases but cannot know that a URL you configured points off your network.

### Qwen3-14B on a Kaggle T4, legal-soundness read (2026-11-08)

`kaggle/run_counsel_pipeline_kaggle.py --model Qwen/Qwen3-14B --lean` runs the same grounded pipeline with a 4-bit 14B model: 18 turns in about 11 minutes including model load (versus 100-140 s *per attempt*
on the 4 GB laptop). Sources: 15 model, 2 guard, 1 fallback; no fabricated authority. I read the 12 English replies against the agreed record and the packet propositions (`counsel_results_q14_s61.json`; my
reading, not a lawyer's). **3 of 12 clearly wrong** (the record "explicitly refutes" a missing link when it shows several; "recovery of a bloody knife from his premises" and "absence of alternative suspects" when the
knife came from a shared storeroom with unidentified blood and the State carries the burden; a reply that cites CRPC 161-162 for the weight of a first in-court identification and asks the appellant to show the
gap that excludes innocence, flipping the burden). 3 more have minor flaws (s. 161-162 cited for CCTV admissibility; "must uphold unless clear error of law" understates appellate re-appraisal; a loose cumulative-chain
phrasing). Same failure families as the 4B model, at about 25% clearly wrong instead of about 33%: with 12 replies the difference is not significant, so a bigger model is faster to run but does **not** fix
legal soundness. Packet-only mode remains the only mode whose law is fully authored.
