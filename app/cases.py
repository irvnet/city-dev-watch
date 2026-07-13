"""Case graph — assembles case histories from extracted observations.

data/cases.json (written by app/extract.py) holds per-meeting observations:
"at this meeting, this case appeared with this status." This module groups those
observations into longitudinal case histories — the layer that answers
"what happened to this case over time" — and provides the query functions
every downstream feature (agent tools, alerts, briefs) talks to.

Histories are derived, never stored as truth: the observations file is the
source of record, and a re-run of this module rebuilds the graph from it.
"""

import argparse
import json
import re
from functools import lru_cache

from app.config import CASES_PATH

CASE_HISTORIES_PATH = CASES_PATH.parent / "case_histories.json"

PENDING_ACTIONS = {"scheduled", "heard", "carried", "adjourned", "other"}
TERMINAL_ACTIONS = {"approved", "denied", "memorialized", "withdrawn", "dismissed"}


def _norm_key(case_number: str) -> str:
    """'Z2026-0025', 'z 2026-0025' and 'Z-2026-0025' collide to one key."""
    return re.sub(r"[^A-Z0-9]", "", case_number.upper())


def _fallback_key(case: dict) -> str | None:
    """Identity for unnumbered items: normalized address + applicant."""
    parts = [case.get("address") or "", case.get("applicant") or ""]
    slug = re.sub(r"[^a-z0-9]", "", "".join(parts).lower())
    return f"addr:{slug}" if slug else None


def _best(appearances: list[dict], field: str) -> str | None:
    """Latest non-null value — later agendas often fill in what earlier ones omit."""
    for app in reversed(appearances):
        if app.get(field):
            return app[field]
    return None


def load_observations() -> list[dict]:
    """Flat list of observations: one per (meeting, case), meeting fields attached."""
    meetings = json.loads(CASES_PATH.read_text())
    observations = []
    for meeting in meetings:
        for case in meeting["cases"]:
            observations.append(
                case
                | {
                    "board": meeting["board"],
                    "source": meeting["source"],
                    "meeting_date": meeting["meeting_date"],
                }
            )
    return observations


def build_histories(observations: list[dict] | None = None) -> list[dict]:
    """Group observations into case histories, sorted appearances, derived status."""
    observations = observations or load_observations()

    grouped: dict[str, list[dict]] = {}
    for obs in observations:
        key = _norm_key(obs["case_number"]) if obs.get("case_number") else _fallback_key(obs)
        if key is None:
            continue
        grouped.setdefault(key, []).append(obs)

    histories = []
    for key, apps in grouped.items():
        apps.sort(key=lambda a: a["meeting_date"] or "")
        latest_action = apps[-1]["action"]
        relief: list[str] = []
        for app in apps:
            for r in app.get("relief_sought", []):
                if r not in relief:
                    relief.append(r)
        histories.append(
            {
                "key": key,
                "case_number": _best(apps, "case_number"),
                "board": apps[-1]["board"],
                "address": _best(apps, "address"),
                "block": _best(apps, "block"),
                "lot": _best(apps, "lot"),
                "applicant": _best(apps, "applicant"),
                "attorney": _best(apps, "attorney"),
                "proposal": _best(apps, "proposal"),
                "relief_sought": relief,
                "status": "decided" if latest_action in TERMINAL_ACTIONS else "pending",
                "latest_action": latest_action,
                "first_seen": apps[0]["meeting_date"],
                "last_seen": apps[-1]["meeting_date"],
                "times_carried": sum(1 for a in apps if a["action"] == "carried"),
                "appearances": [
                    {
                        "meeting_date": a["meeting_date"],
                        "board": a["board"],
                        "source": a["source"],
                        "action": a["action"],
                        "action_detail": a.get("action_detail"),
                        "relief_sought": a.get("relief_sought", []),
                    }
                    for a in apps
                ],
            }
        )
    histories.sort(key=lambda h: h["last_seen"] or "", reverse=True)
    return histories


@lru_cache(maxsize=1)
def _graph() -> list[dict]:
    return build_histories()


def get_case(case_number: str) -> dict | None:
    key = _norm_key(case_number)
    return next((h for h in _graph() if h["key"] == key), None)


def find_by_address(query: str) -> list[dict]:
    q = query.lower()
    return [h for h in _graph() if h["address"] and q in h["address"].lower()]


def search_cases(
    board: str | None = None,
    status: str | None = None,
    latest_action: str | None = None,
    relief_contains: str | None = None,
    applicant_contains: str | None = None,
    attorney_contains: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Filter case histories; all criteria optional and ANDed."""
    results = _graph()
    if board:
        results = [h for h in results if h["board"] == board]
    if status:
        results = [h for h in results if h["status"] == status]
    if latest_action:
        results = [h for h in results if h["latest_action"] == latest_action]
    if relief_contains:
        q = relief_contains.lower()
        results = [h for h in results if any(q in r.lower() for r in h["relief_sought"])]
    if applicant_contains:
        q = applicant_contains.lower()
        results = [h for h in results if h["applicant"] and q in h["applicant"].lower()]
    if attorney_contains:
        q = attorney_contains.lower()
        results = [h for h in results if h["attorney"] and q in h["attorney"].lower()]
    if date_from:
        results = [h for h in results if h["last_seen"] and h["last_seen"] >= date_from]
    if date_to:
        results = [h for h in results if h["first_seen"] and h["first_seen"] <= date_to]
    return results


def timeline_text(history: dict) -> str:
    """Human-readable case timeline — the shape agent tools return."""
    header = (
        f"Case {history['case_number'] or '(no number)'} — {history['proposal'] or 'n/a'}\n"
        f"Address: {history['address'] or 'n/a'} | Applicant: {history['applicant'] or 'n/a'}"
        f" | Attorney: {history['attorney'] or 'n/a'}\n"
        f"Board: {history['board']} | Status: {history['status']}"
        f" (latest: {history['latest_action']}) | Carried {history['times_carried']}x\n"
        f"Relief: {', '.join(history['relief_sought']) or 'none listed'}"
    )
    lines = [
        f"  {a['meeting_date']}: {a['action']}"
        + (f" — {a['action_detail']}" if a.get("action_detail") else "")
        + f" [{a['source']}]"
        for a in history["appearances"]
    ]
    return header + "\nTimeline:\n" + "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build case histories from data/cases.json.")
    parser.add_argument("--case", help="Print one case's timeline and exit.")
    args = parser.parse_args()

    if args.case:
        history = get_case(args.case)
        print(timeline_text(history) if history else f"No case found for {args.case}")
    else:
        histories = build_histories()
        CASE_HISTORIES_PATH.write_text(json.dumps(histories, indent=1))
        decided = sum(1 for h in histories if h["status"] == "decided")
        multi = sum(1 for h in histories if len(h["appearances"]) > 1)
        print(
            f"{len(histories)} cases from {CASES_PATH.name} → {CASE_HISTORIES_PATH.name}\n"
            f"decided: {decided} | pending: {len(histories) - decided} | "
            f"multi-appearance: {multi}"
        )
