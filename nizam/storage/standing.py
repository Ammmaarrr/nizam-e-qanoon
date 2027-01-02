"""A law's standing on the date asked (INV-5; D-427).

mv_instrument_serving holds one standing per law: its standing now, with the dates that decide it. Read for another
date it was wrong both ways: at 1950 the 1973 Constitution was "In force", and a law repealed in 2002 was "Repealed"
in 1990. standing_at() turns the record into the standing at `as_of`, from its own dates and nothing else:

    not_yet / not_yet_made        as_of is before the law was made: before its enactment date and before the first day
                                  of its catalogue year, whichever is earlier (127 laws' dates and years disagree)
    not_yet / not_yet_commenced   made, but its recorded commencement is later
    current / in_force_then       it stopped being law on a recorded later date
    anything else                 unchanged. A repeal whose date is not established says nothing about an earlier day.
"""
from __future__ import annotations

from datetime import date

# the record's end date is the day the law stopped being law; the others are bounds or carry no date
DATED_ENDS = frozenset({"ordinance_lapsed", "repealed", "replaced_by_later_act", "repealed_in_each_territory",
                        "superseded_by_later_instrument", "repealed_official_print_note"})


def _d(value) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def standing_at(as_of: date, *, currency: str | None, reason: str | None, year: int | None = None, enacted_on=None,
                commenced_on=None, not_current_from=None, repealed_on=None) -> tuple[str | None, str | None]:
    if currency is None:
        return currency, reason
    made = [d for d in (_d(enacted_on), date(year, 1, 1) if year else None) if d]
    if made and as_of < min(made):
        return "not_yet", "not_yet_made"
    commenced = _d(commenced_on)
    if commenced and as_of < commenced:
        return "not_yet", "not_yet_commenced"
    if currency == "not_current" and reason in DATED_ENDS:
        end = _d(repealed_on) or _d(not_current_from)
        if end and as_of < end:
            return "current", "in_force_then"
    return currency, reason
