"""Saved questions are deleted after 30 days (the owner's ruling, D-427; migration 0163).

    erase_old(days)      run erase_old_questions once; {runs, prompts} deleted
    keep_erasing(stop)   the API's background loop: once shortly after start, then every EVERY_S

The rule lives in the database function: it refuses fewer than 30 days whoever calls it. The API runs it because the API
is what is always running where questions are saved; `./nz retention` runs it by hand.
"""
from __future__ import annotations

import logging
import os

from nizam.storage.db import connect

EVERY_S = 6 * 3600
FIRST_S = 90
log = logging.getLogger("nizam.retention")


def days() -> int:
    return max(30, int(os.environ.get("NIZAM_QUESTION_DAYS", "30")))


def erase_old(n: int | None = None, connect_fn=connect) -> dict:
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("SELECT runs, prompts FROM erase_old_questions(%s)", (n or days(),))
        runs, prompts = cur.fetchone()
        conn.commit()
    return dict(runs=runs, prompts=prompts)


def keep_erasing(stop, erase=erase_old, first_s: float = FIRST_S, every_s: float = EVERY_S) -> None:
    wait = first_s
    while not stop.wait(wait):
        wait = every_s
        try:
            done = erase()
            if done["runs"]:
                log.warning("saved questions past %d days deleted: %d", days(), done["runs"])
        except Exception as exc:                        # noqa: BLE001 -- tried again at the next turn
            log.warning("saved questions were not deleted this time: %s", type(exc).__name__)


if __name__ == "__main__":
    print("deleted: {runs} saved questions, {prompts} prompts".format(**erase_old()))
