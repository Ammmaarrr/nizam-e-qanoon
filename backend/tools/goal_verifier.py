"""
Goal Verifier CLI

Implements a repository-scoped `/goal`-style verifier inspired by Claude's Goal skill.
Usage examples:
  python tools/goal_verifier.py --goal ingest
  python tools/goal_verifier.py --goal index --dry-run
  python tools/goal_verifier.py --goal seed --interactive

The script performs:
  - environment and connectivity prechecks
  - runs the requested action (ingest, index, seed, train, start-backend)
  - runs lightweight post-conditions to verify success
  - on failure: stops further steps and emits diagnostic details

Keep this script lightweight — it orchestrates existing project scripts.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Optional
import re
import shlex

import asyncpg
import requests

# Ensure repo's app package is importable
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from app.core.config import settings


@dataclass
class Result:
    ok: bool
    message: str
    details: Optional[dict] = None


def run_subprocess(cmd, cwd=None, env=None, shell=False, check=True):
    print(f"Running: {' '.join(cmd) if isinstance(cmd, (list,tuple)) else cmd}")
    try:
        res = subprocess.run(cmd, cwd=cwd, env=env, shell=shell, check=check, capture_output=True, text=True)
        print(res.stdout)
        if res.stderr:
            print(res.stderr)
        return Result(True, "OK", {"returncode": res.returncode, "stdout": res.stdout, "stderr": res.stderr})
    except subprocess.CalledProcessError as e:
        return Result(False, f"Command failed: {e}", {"returncode": getattr(e, 'returncode', None), "stdout": getattr(e, 'stdout', None), "stderr": getattr(e, 'stderr', None)})


async def precheck_db():
    dsn = settings.DATABASE_URL
    print(f"Precheck: testing DB connectivity to {dsn}")
    # Normalize SQLAlchemy-style DSN e.g. postgresql+asyncpg:// -> postgresql://
    if "+" in dsn and dsn.startswith("postgresql+"):
        dsn_norm = dsn.replace("postgresql+asyncpg://", "postgresql://", 1)
    else:
        dsn_norm = dsn
    try:
        conn = await asyncpg.connect(dsn_norm)
        await conn.close()
        return Result(True, "DB reachable")
    except Exception as e:
        return Result(False, f"DB connection failed: {e}")


def precheck_qdrant():
    url = settings.QDRANT_URL.rstrip("/") + "/collections"
    print(f"Precheck: testing Qdrant at {settings.QDRANT_URL}")
    try:
        r = requests.get(url, timeout=5)
        if r.status_code in (200, 201, 404):
            return Result(True, "Qdrant reachable", {"status_code": r.status_code})
        return Result(False, f"Qdrant returned {r.status_code}", {"text": r.text})
    except Exception as e:
        return Result(False, f"Qdrant connection failed: {e}")


def postcheck_statutes_count(min_count: int = 1) -> Result:
    """Check that the `statutes` table has at least `min_count` rows."""
    dsn = settings.DATABASE_URL

    async def _run():
        try:
            conn = await asyncpg.connect(dsn)
            cnt = await conn.fetchval("SELECT count(*) FROM statutes")
            await conn.close()
            if cnt is None:
                return Result(False, "Could not fetch statutes count")
            if cnt >= min_count:
                return Result(True, f"statutes rows = {cnt}")
            return Result(False, f"statutes rows = {cnt} < {min_count}")
        except Exception as e:
            return Result(False, f"DB postcheck failed: {e}")

    return asyncio.run(_run())


def postcheck_citations_increased(before: int) -> Result:
    dsn = settings.DATABASE_URL

    async def _run():
        try:
            conn = await asyncpg.connect(dsn)
            cnt = await conn.fetchval("SELECT count(*) FROM statute_judgment_citations")
            await conn.close()
            if cnt is None:
                return Result(False, "Could not fetch citation count")
            if cnt > before:
                return Result(True, f"citations increased: {before} -> {cnt}")
            return Result(False, f"citations not increased: {before} -> {cnt}")
        except Exception as e:
            return Result(False, f"DB postcheck failed: {e}")

    return asyncio.run(_run())


def qdrant_collection_count(collection_name: str) -> Result:
    base = settings.QDRANT_URL.rstrip("/")
    # Qdrant has /collections/<name>/points/count in newer versions; try a couple endpoints
    endpoints = [f"{base}/collections/{collection_name}/points/count", f"{base}/collections/{collection_name}/info", f"{base}/collections/{collection_name}/stats"]
    for url in endpoints:
        try:
            r = requests.get(url, timeout=6)
            if r.status_code == 200:
                try:
                    j = r.json()
                    # try to extract a sensible count field
                    for key in ("count", "points_count", "vectors_count", "points", "result"):
                        if isinstance(j, dict) and key in j:
                            return Result(True, "OK", {"endpoint": url, "value": j[key]})
                    return Result(True, "OK", {"endpoint": url, "json": j})
                except Exception:
                    return Result(True, "OK", {"endpoint": url, "text": r.text[:200]})
            else:
                # continue to next endpoint
                continue
        except Exception:
            continue
    return Result(False, "Could not get collection info from Qdrant")


def _compare(op: str, a: int, b: int) -> bool:
    if op == ">=":
        return a >= b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    if op == "<":
        return a < b
    if op == "==":
        return a == b
    return False


def build_predicate(condition: str):
    """Return a predicate function that evaluates the condition.

    The predicate returns (met: bool, reason: str, metric: Optional[int], impossible: bool).
    Supported patterns:
      - 'pytest exits 0' or 'tests pass'
      - 'statutes count >= N' or 'statutes >= N'
      - 'qdrant <collection> >= N' or 'qdrant collection <name> >= N'
      - 'command: <shell command>' (expects exit code 0)
    """
    cond = condition.strip().lower()

    if cond in ("pytest exits 0", "tests pass", "pytest passes", "all tests pass"):
        def pred():
            # run pytest in backend
            try:
                p = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=os.path.join(REPO_ROOT, "backend"))
                if p.returncode == 0:
                    return True, "pytest exited 0", None, False
                else:
                    return False, f"pytest returned {p.returncode}", None, False
            except Exception as e:
                return False, f"pytest failed to run: {e}", None, False

        return pred

    m = re.match(r"statutes(?: count)?\s*(>=|<=|>|<|==)\s*(\d+)", cond)
    if m:
        op, num = m.group(1), int(m.group(2))
        def pred():
            try:
                cnt = asyncio.run(_fetch_statutes_count())
                if _compare(op, cnt, num):
                    return True, f"statutes count = {cnt} {op} {num}", cnt, False
                return False, f"statutes count = {cnt} not {op} {num}", cnt, False
            except Exception as e:
                return False, f"statutes count check failed: {e}", None, False
        return pred

    m2 = re.match(r"qdrant(?: collection)?\s*(\S+)\s*(>=|<=|>|<|==)\s*(\d+)", cond)
    if m2:
        collection, op, num = m2.group(1), m2.group(2), int(m2.group(3))
        def pred():
            col = qdrant_collection_count(collection)
            if not col.ok:
                return False, f"qdrant query failed: {col.message}", None, False
            # try to extract numeric
            val = None
            if col.details:
                for k in ("count", "points_count", "vectors_count", "points", "value"):
                    if k in col.details and isinstance(col.details[k], int):
                        val = col.details[k]
                        break
                if val is None:
                    # try numeric in text
                    for v in col.details.values():
                        try:
                            if isinstance(v, int):
                                val = v
                                break
                        except Exception:
                            continue
            if val is None:
                return False, "qdrant returned non-numeric collection info", None, False
            if _compare(op, val, num):
                return True, f"qdrant {collection} = {val} {op} {num}", val, False
            return False, f"qdrant {collection} = {val} not {op} {num}", val, False

        return pred

    # command: <shell command>
    if cond.startswith("command:"):
        cmd = condition.partition(":")[2].strip()
        def pred():
            try:
                p = subprocess.run(cmd, shell=True)
                if p.returncode == 0:
                    return True, f"command exited 0", None, False
                return False, f"command returned {p.returncode}", None, False
            except Exception as e:
                return False, f"command failed: {e}", None, False
        return pred

    # fallback: interpret condition as a shell command expecting exit 0
    def pred_fallback():
        try:
            p = subprocess.run(condition, shell=True)
            if p.returncode == 0:
                return True, "command exited 0", None, False
            return False, f"command returned {p.returncode}", None, False
        except Exception as e:
            return False, f"command failed: {e}", None, False

    return pred_fallback


async def _fetch_statutes_count() -> int:
    dsn = settings.DATABASE_URL
    try:
        conn = await asyncpg.connect(dsn)
        cnt = await conn.fetchval("SELECT count(*) FROM statutes")
        await conn.close()
        return int(cnt or 0)
    except Exception:
        return 0


def run_goal_loop(predicate, action_cmd: Optional[str] = None, max_turns: int = 20, interval: float = 3.0, dry_run: bool = False) -> Result:
    """Run a Claude-like loop: each turn optionally runs `action_cmd`, then evaluates `predicate`.

    The predicate should return (met, reason, metric, impossible).
    """
    last_metric = None
    no_progress_turns = 0
    for turn in range(1, max_turns + 1):
        print(f"\n=== Turn {turn}/{max_turns} ===")
        # run action command if provided
        if action_cmd:
            if dry_run:
                print(f"Dry-run: would run action: {action_cmd}")
            else:
                print(f"Running action: {action_cmd}")
                try:
                    res = subprocess.run(action_cmd, shell=True, cwd=REPO_ROOT)
                    print(f"Action exit: {res.returncode}")
                except Exception as e:
                    return Result(False, f"Action failed: {e}")

        # evaluate predicate
        try:
            met, reason, metric, impossible = predicate()
        except TypeError:
            # predicate may be async or return different shape
            r = predicate()
            met, reason, metric, impossible = (r[0], r[1], r[2] if len(r) > 2 else None, False)
        print(f"Evaluator: met={met}; reason={reason}; metric={metric}")
        if met:
            return Result(True, f"Condition met on turn {turn}: {reason}")
        if impossible:
            return Result(False, f"Condition judged impossible on turn {turn}: {reason}")

        # progress detection
        if metric is not None:
            if last_metric is None or metric != last_metric:
                last_metric = metric
                no_progress_turns = 0
            else:
                no_progress_turns += 1
        else:
            no_progress_turns += 1

        if no_progress_turns >= 5:
            return Result(False, f"No measurable progress for {no_progress_turns} turns; aborting. Last reason: {reason}")

        time.sleep(interval)

    return Result(False, f"Max turns reached ({max_turns}) without meeting condition. Last reason: {reason}")


def run_goal(goal: str, dry_run: bool = False, interactive: bool = False) -> Result:
    goal = goal.lower()
    if goal == "ingest":
        if dry_run:
            return Result(True, "Dry-run: ingest would run backend/upload_statutes.py")
        # capture citations before
        before = None
        try:
            before = asyncio.run(_fetch_citation_count())
        except Exception:
            before = None

        res = run_subprocess([sys.executable, "upload_statutes.py"], cwd=os.path.join(REPO_ROOT, "backend"))
        if not res.ok:
            return res
        # postcheck: statutes rows
        post = postcheck_statutes_count(1)
        return post

    if goal == "seed":
        if dry_run:
            return Result(True, "Dry-run: seed would run backend/db/seed.py")
        # capture before citations
        try:
            before = asyncio.run(_fetch_citation_count())
        except Exception:
            before = 0
        res = run_subprocess([sys.executable, "db/seed.py"], cwd=os.path.join(REPO_ROOT, "backend"))
        if not res.ok:
            return res
        post = postcheck_citations_increased(before)
        return post

    if goal == "index":
        if dry_run:
            return Result(True, "Dry-run: index would run the project's index builder (if present)")
        # try to run a common script location
        index_script = os.path.join(REPO_ROOT, "backend", "services", "rag", "build_index.py")
        if os.path.exists(index_script):
            res = run_subprocess([sys.executable, index_script], cwd=os.path.join(REPO_ROOT, "backend"))
            if not res.ok:
                return res
        else:
            return Result(False, f"Index script not found at {index_script}")
        # post-check: qdrant collection
        col = qdrant_collection_count(settings.QDRANT_STATUTES_COLLECTION)
        return col

    if goal == "train":
        if dry_run:
            return Result(True, "Dry-run: train would run ml/training/train_lora.py")
        train_script = os.path.join(REPO_ROOT, "ml", "training", "train_lora.py")
        if not os.path.exists(train_script):
            return Result(False, f"Train script not found at {train_script}")
        res = run_subprocess([sys.executable, train_script], cwd=os.path.join(REPO_ROOT, "ml", "training"))
        return res

    if goal == "start-backend":
        if dry_run:
            return Result(True, "Dry-run: would run start_backend.bat")
        bat = os.path.join(REPO_ROOT, "start_backend.bat")
        if os.name == "nt":
            # On Windows, use cmd /c
            res = run_subprocess(["cmd", "/c", bat], cwd=REPO_ROOT)
        else:
            res = run_subprocess(["sh", bat], cwd=REPO_ROOT)
        return res

    return Result(False, f"Unknown goal: {goal}")


async def _fetch_citation_count() -> int:
    dsn = settings.DATABASE_URL
    try:
        conn = await asyncpg.connect(dsn)
        cnt = await conn.fetchval("SELECT count(*) FROM statute_judgment_citations")
        await conn.close()
        return int(cnt or 0)
    except Exception:
        return 0


def main():
    parser = argparse.ArgumentParser(description="Goal verifier CLI — prechecks, run, postchecks")
    parser.add_argument("--goal", required=True, choices=["ingest", "index", "seed", "train", "start-backend"]) 
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--interactive", action="store_true")
    # looped goal mode (Claude-like)
    parser.add_argument("--loop", action="store_true", help="Run in looped goal mode: evaluate a condition across turns")
    parser.add_argument("--condition", type=str, help="Condition to evaluate, e.g. 'pytest exits 0' or 'statutes count >= 100'")
    parser.add_argument("--command", type=str, help="Optional action command to run each turn (shell) — overrides goal when loop is on")
    parser.add_argument("--max-turns", type=int, default=20, help="Maximum turns to attempt in looped mode")
    parser.add_argument("--interval", type=float, default=3.0, help="Seconds to wait between turns in looped mode")
    args = parser.parse_args()

    print("Goal Verifier — prechecks starting...")
    if args.dry_run:
        print("Dry-run: skipping network prechecks")
        db_pre = Result(True, "skipped")
        q_pre = Result(True, "skipped")
    else:
        db_pre = asyncio.run(precheck_db())
        q_pre = precheck_qdrant()
        if not db_pre.ok:
            print(f"PRECHECK FAILED: {db_pre.message}")
            sys.exit(2)
        if not q_pre.ok:
            print(f"QDRANT WARNING: {q_pre.message} — continuing (some goals don't require Qdrant)")

    if args.interactive:
        ans = input(f"About to run goal '{args.goal}'. Proceed? [y/N]: ")
        if ans.strip().lower() not in ("y", "yes"):
            print("Cancelled by user.")
            sys.exit(0)

    # If loop mode is requested, run the looped evaluator
    if args.loop:
        if not args.condition:
            print("--loop requires --condition to be provided")
            sys.exit(2)
        # Build evaluator predicate
        predicate = build_predicate(args.condition)
        action_cmd = args.command
        loop_res = run_goal_loop(predicate, action_cmd=action_cmd, max_turns=args.max_turns, interval=args.interval, dry_run=args.dry_run)
        if loop_res.ok:
            print("\nLOOP GOAL SUCCESS:", loop_res.message)
            sys.exit(0)
        else:
            print("\nLOOP GOAL FAILED:", loop_res.message)
            sys.exit(3)

    result = run_goal(args.goal, dry_run=args.dry_run, interactive=args.interactive)
    if result.ok:
        print("\nGOAL SUCCESS:", result.message)
        if result.details:
            print(result.details)
        sys.exit(0)
    else:
        print("\nGOAL FAILED:", result.message)
        if result.details:
            print(result.details)
        sys.exit(3)


if __name__ == "__main__":
    main()
