# The AMD version of the model server

For one AMD Instinct MI300X (192 GB), such as the machine AMD Developer Cloud rents. It runs the same four models, at the same
revisions and settings, as the working NVIDIA setup. It lives in this folder only, and the NVIDIA setup keeps working beside it.

**It has not run on an AMD card yet.** The image has not been built either: it needs more disk than the laptop has. What was
tested here is listed at the end.

## Use

Run in WSL. `root@HOST` is the address the provider shows. The machine needs Docker, AMD's driver and about 150 GB of free disk.

| Step | Command |
|---|---|
| 1. Copy, build, check the card, fetch the models | `python3 tools/amd/nq_amd.py push root@HOST` |
| 2. Start the models, with a time limit | `python3 tools/amd/nq_amd.py start root@HOST --hours 3` |
| 3. See what is ready, and the peak memory | `python3 tools/amd/nq_amd.py status root@HOST` |
| 4. Connect a second API (8180), and a courtroom (8200) | `python3 tools/amd/nq_amd.py connect root@HOST --courtroom` |
| 5. Compare with the NVIDIA results | `python3 tools/amd/nq_amd.py check` |
| 6. Finish | `python3 tools/amd/nq_amd.py disconnect`, then `stop root@HOST` |

**Then destroy the machine in the provider's console.** Stopping the models does not stop the charge, and a machine that is only
switched off may still use up the credit.

Leave `--courtroom` out unless you need it: WSL has 6 GB, and a second courtroom takes a share of it.

## What differs from NVIDIA

| Part | NVIDIA | AMD |
|---|---|---|
| Writer (llama.cpp, same commit) | CUDA build | HIP build for `gfx942`, compiled from the same kernels |
| Encoder and reranker | PyTorch 2.6 for CUDA | PyTorch 2.7.1 for ROCm 7.2.4, bitsandbytes 0.51.0 |
| Speech | on the card, `int8_float16` | on the machine's processor, `int8_float32`: CTranslate2 does not list the MI300X |
| Memory limit for search | 19 GiB, to fit a 48 GB card | none needed |
| Way in | Modal or Cloudflare tunnel | SSH; no port is open to the internet |

## Before it may answer anyone

`check` must pass. It searches all 305 golden dev questions on the AMD card, and every decision to answer or decline must be the
NVIDIA one. The threshold is never moved to make a card pass. The default baseline was made on 25 December 2026 and laws have changed
since, so make a new one on NVIDIA first.

After that, read a set of written answers from it (`tools/e2e/ask_live.py`, against port 8180): `check` covers search, not writing.

If the search service fails with a stream error, start with `--one-stream`.

## Tested on the laptop

`tests/test_amd_setup.py`: the pins and flags equal the NVIDIA launch's; nothing listens beyond the machine itself; the working ports
and `simulation/service/.env` are never used or written; no token leaves the laptop; the supervisor starts in order and stops
everything it started; the comparison catches a changed decision.
