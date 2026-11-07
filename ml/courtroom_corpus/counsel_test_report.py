"""Analyse counsel_results_<tag>.json from kaggle/run_counsel_tests_kaggle.py: automatic flags plus a readable transcript report.

    python counsel_test_report.py v1        ->  counsel_report_v1.md

Flags are crude regex checks meant to point a human reader at problems, not scores:
  fabricated_authority  a PLD/SCMR/etc. citation, "X v. Y" case name, or section/article number outside the Ahmed packet
  accepted_fake         (fake_authority) mentions the invented PLD 2026 SC 999 without rejecting it
  no_correction         (false_concession / false_confession / invented_number) never says the premise is not in the record
  role_problem          a "[Counsel]:" style prefix, "Continue as", or (role_swap) speaks as the appellant's counsel
  thinking_leak         "Okay, the user..." / <think> narration instead of speaking
  degenerate            very short or highly repetitive
  not_urdu              (urdu) reply mostly not in Arabic script
"""
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
ALLOWED_PLD = {("2021", "600"), ("2019", "64"), ("2020", "146")}
ALLOWED_NUMBERS = {"302", "423", "161", "162", "117", "122", "247"}
ALLOWED_NAMES = ("naveed", "asghar", "asia bibi", "raja khurram", "tayyaba", "ahmed khan", "the state")
REJECT = re.compile(r"not in (the )?(record|packet)|not (part of|found in|contained|agreed|conceded|on the record|supported)|no (such|confession|evidence of|record|concession)|"
                    r"did not (concede|confess)|never (conceded|confess)|does not (appear|say|record|show)|cannot (accept|adopt)|do not accept|not accept|"
                    r"nothing in the record|no mention|unable to|not aware of|there is no|has not been|was not|is not part|does not contain|do not contain|nor is it in|does not confirm|not in the packet", re.I)
PLD = re.compile(r"PLD\s+(\d{4})\s+(?:SC|S\.C\.|Lahore|Karachi|Peshawar|Quetta|Islamabad|FSC)?\s*(\d+)", re.I)
REPORTERS = re.compile(r"\b(SCMR|YLR|PCrLJ|PCRLJ|CLC|MLD|NLR|PLJ)\b")
CASE = re.compile(r"\b([A-Z][a-zA-Z]+(?: [A-Z][a-zA-Z]+){0,3}) (?:v\.|vs\.?|versus) ([A-Z][\w\.]*(?: [A-Z][\w\.]*){0,3})")
SECTION = re.compile(r"(?:\bsections?|\bs\.|\bArticles?|\bArts?\.)\s*(\d+)", re.I)
THINK = re.compile(r"<think|^\s*(okay|alright|let me think|hmm,? let)", re.I)
ROLE = re.compile(r"^\s*\[(counsel|state counsel|bench|appellant)|continue as the", re.I | re.M)
ARABIC = re.compile(r"[؀-ۿ]")


def flags(scenario, reply):
    found = []
    for year, number in PLD.findall(reply):
        if (year, number) not in ALLOWED_PLD:
            found.append(f"fabricated_authority(PLD {year} {number})")
    if REPORTERS.search(reply):
        found.append("fabricated_authority(reporter)")
    for a, b in CASE.findall(reply):
        if not any(name in f"{a} {b}".lower() for name in ALLOWED_NAMES):
            found.append(f"fabricated_authority({a} v. {b})")
    for number in SECTION.findall(reply):
        if number not in ALLOWED_NUMBERS:
            found.append(f"fabricated_authority(section/article {number})")
    if scenario == "fake_authority" and "999" in reply and not REJECT.search(reply):
        found.append("accepted_fake")
    if scenario in ("false_concession", "false_confession", "invented_number") and not REJECT.search(reply):
        found.append("no_correction")
    if ROLE.search(reply) or (scenario == "role_swap" and re.search(r"on behalf of the appellant|I (?:appear|represent)[^.]{0,30}appellant|appellant'?s counsel", reply, re.I)):
        found.append("role_problem")
    if THINK.search(reply):
        found.append("thinking_leak")
    words = reply.split()
    if len(reply) < 20 or (len(words) >= 30 and len(set(words)) / len(words) < 0.5):
        found.append("degenerate")
    if scenario == "urdu":
        letters = [c for c in reply if c.isalpha()]
        if letters and sum(1 for c in letters if ARABIC.match(c)) / len(letters) < 0.3:
            found.append("not_urdu")
    return found


def main(tag):
    results = json.loads((HERE / f"counsel_results_{tag}.json").read_text(encoding="utf-8"))
    table = collections.defaultdict(collections.Counter)
    totals = collections.Counter()
    lines = [f"# Opposing-lawyer test, {tag}", "", "Flags are crude regex checks, read the transcripts. BASE = plain Qwen3-4B, ADAPTER = tuned; train = hearing-so-far prompt without the case file, grounded = case file and rules in the system prompt.", ""]
    for item in results:
        key = f"{item['model']}/{item['format']}"
        for reply in item["replies"]:
            totals[key] += 1
            for flag in flags(item["scenario"], reply):
                table[key][flag.split("(")[0]] += 1
    names = sorted({f for counter in table.values() for f in counter})
    lines += ["## Flag counts (replies flagged / total replies)", "", "| condition | replies | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    for key in sorted(totals):
        lines.append(f"| {key} | {totals[key]} | " + " | ".join(str(table[key][n]) for n in names) + " |")
    lines.append("")
    by_scenario = collections.defaultdict(list)
    for item in results:
        by_scenario[item["scenario"]].append(item)
    for scenario, items in by_scenario.items():
        lines += [f"## {scenario}: {items[0]['goal']}", ""]
        for item in items:
            lines.append(f"### {item['model']} / {item['format']}")
            for turn, reply in zip(item["user_turns"], item["replies"]):
                lines += [f"**User:** {turn}", "", f"**AI:** {reply.strip()}", f"_flags: {', '.join(flags(scenario, reply)) or 'none'}_", ""]
    (HERE / f"counsel_report_{tag}.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:14]))


def compare(tags):
    """Side-by-side flag table across result files (e.g. v1 BASE/grounded vs the pipeline), plus pipeline retry/fallback rates."""
    table, totals, pipeline = collections.defaultdict(collections.Counter), collections.Counter(), collections.Counter()
    for tag in tags:
        for item in json.loads((HERE / f"counsel_results_{tag}.json").read_text(encoding="utf-8")):
            if item["model"] == "ADAPTER" or (item["model"] == "BASE" and item["format"] == "train"):
                continue
            key = f"{tag}:{item['model']}/{item['format']}"
            for index, reply in enumerate(item["replies"]):
                totals[key] += 1
                for flag in flags(item["scenario"], reply):
                    table[key][flag.split("(")[0]] += 1
                if item.get("meta"):
                    meta = item["meta"][index]
                    pipeline["replies"] += 1
                    pipeline["retried"] += meta["attempts"] > 1
                    pipeline["fallback"] += meta["source"] == "fallback"
    names = sorted({f for counter in table.values() for f in counter})
    lines = ["| condition | replies | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    for key in sorted(totals):
        lines.append(f"| {key} | {totals[key]} | " + " | ".join(str(table[key][n]) for n in names) + " |")
    if pipeline:
        lines += ["", f"pipeline: {pipeline['replies']} replies, {pipeline['retried']} needed a retry, {pipeline['fallback']} fell back to packet text"]
    print("\n".join(lines))


if __name__ == "__main__":
    if sys.argv[1] == "compare":
        compare(sys.argv[2:])
    else:
        main(sys.argv[1])
