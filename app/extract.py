"""Structured case extraction — turns agenda PDFs into case observations.

Where ingest.py prepares text for semantic search (the semantic index), this module
reads each agenda and extracts every case/application item as a structured record
(the case graph's raw material). Output is data/cases.json: a list of meetings,
each with its observed cases. Histories are assembled from these observations
in app/cases.py — extraction records facts per meeting, it does not link them.
"""

import argparse
import json
import logging
import re
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import CASES_PATH, EXTRACT_MODEL, load_env
from app.ingest import ensure_pdf, extract_text, load_inventory

logger = logging.getLogger(__name__)

Action = Literal[
    "scheduled", "heard", "carried", "adjourned", "approved", "denied",
    "memorialized", "withdrawn", "dismissed", "other",
]


class CaseRecord(BaseModel):
    """One agenda item concerning a specific application/case."""

    case_number: str | None = Field(
        None,
        description="Case/application number exactly as printed, e.g. 'Z2026-0025' or 'P25-046'. None if not printed.",
    )
    address: str | None = Field(None, description="Street address of the subject property, if given.")
    block: str | None = Field(None, description="Tax block, if given.")
    lot: str | None = Field(None, description="Tax lot(s), if given.")
    applicant: str | None = Field(None, description="Applicant name as printed.")
    attorney: str | None = Field(None, description="Applicant's attorney, if named.")
    proposal: str | None = Field(None, description="One-sentence summary of what is proposed.")
    relief_sought: list[str] = Field(
        default_factory=list,
        description="Each variance/approval requested, e.g. 'c variance - rear yard setback', 'minor site plan'.",
    )
    action: Action = Field(
        description="What the agenda says is happening with this item at this meeting: "
        "scheduled (on the agenda to be heard), heard, carried (postponed to a later date), "
        "adjourned, approved, denied, memorialized (resolution of a prior decision), "
        "withdrawn, dismissed, or other."
    )
    action_detail: str | None = Field(
        None, description="Verbatim status language, e.g. 'Carried from the meeting of March 3, 2026'."
    )
    energov_url: str | None = Field(
        None,
        description="The item's case-detail URL if printed (jerseycitynj-energovpub.tylerhost.net "
        "or data.jerseycitynj.gov link listed under this item). Copy exactly; None if absent.",
    )


class MeetingExtract(BaseModel):
    """Everything extracted from one agenda document."""

    meeting_date: str | None = Field(
        None, description="Meeting date from the document header, ISO format YYYY-MM-DD."
    )
    cases: list[CaseRecord] = Field(default_factory=list)


EXTRACT_PROMPT = """You are extracting structured records from a municipal board meeting agenda
(Jersey City {board}). List EVERY agenda item that concerns a specific development
application or case — new applications, items being heard, carried/adjourned items, and
memorializations of resolutions all count. Skip purely procedural items (roll call,
approval of minutes, general public comment) that reference no specific case.

Rules:
- Copy case numbers exactly as printed. Never invent one when it is missing.
- Items listed under a memorialization/resolutions section get action=memorialized.
- Items marked carried, adjourned, or postponed get that action even if also described.
- Determine action from the item's OWN status language only (e.g. a 'CARRIED TO ...' line
  under that item). Never apply general meeting advisories (like a 10PM carryover advisory)
  to individual items. An item listed to be heard with no status language is 'scheduled'.
- Relief is often inline in the 'For:' line (e.g. "Major Site Plan with 'c' variances",
  "with deviations") — record each variance/deviation/approval mentioned there in
  relief_sought, alongside the base approval type.
- Most items print a case-detail URL (energovpub/tylerhost or data.jerseycitynj.gov) —
  copy it exactly into energov_url, rejoining line-wrapped URLs. Never invent one.
- meeting_date comes from the document itself.

AGENDA TEXT:
{text}"""


def _extract_once(text: str, board: str, model: str) -> MeetingExtract:
    llm = ChatOpenAI(model=model, temperature=0, max_completion_tokens=16000)
    return llm.with_structured_output(MeetingExtract).invoke(
        EXTRACT_PROMPT.format(board=board, text=text)
    )


def _expected_case_count(text: str) -> int:
    """Deterministic sanity signal: agendas print 'Case:' per item."""
    return len(re.findall(r"\bCase:", text))


def extract_meeting(text: str, board: str, model: str = EXTRACT_MODEL) -> MeetingExtract:
    """Extract with a completeness guardrail.

    Long agendas can silently truncate structured output (the model stops early).
    If the extracted count falls well short of the document's own 'Case:' marker
    count, split at a case boundary and extract each half, then merge.
    """
    result = _extract_once(text, board, model)
    expected = _expected_case_count(text)
    if expected == 0 or len(result.cases) >= 0.7 * expected:
        return result

    logger.warning(
        "Undercount (%d extracted vs ~%d expected) — retrying in two halves",
        len(result.cases), expected,
    )
    mid = text.find("Case:", len(text) // 2)
    if mid <= 0:
        return result
    first = _extract_once(text[:mid], board, model)
    second = _extract_once(text[mid:], board, model)
    return MeetingExtract(
        meeting_date=first.meeting_date or second.meeting_date,
        cases=first.cases + second.cases,
    )


def run(limit: int | None = None, model: str = EXTRACT_MODEL) -> list[dict]:
    """Extract agendas from the inventory; write data/cases.json."""
    load_env()
    meetings: list[dict] = []

    for row in load_inventory()[:limit]:
        pdf_path = ensure_pdf(row)
        if pdf_path is None:
            continue
        text = extract_text(pdf_path)
        try:
            result = extract_meeting(text, board=row["board"], model=model)
        except Exception as exc:
            logger.warning("Extraction failed for %s: %s", row["title"], exc)
            continue
        meetings.append(
            {
                "board": row["board"],
                "source": row["title"],
                "meeting_date": result.meeting_date,
                "cases": [c.model_dump() for c in result.cases],
            }
        )
        logger.info("%s (%s): %d cases", row["title"], result.meeting_date, len(result.cases))

    CASES_PATH.write_text(json.dumps(meetings, indent=1))
    logger.info("Wrote %d meetings to %s", len(meetings), CASES_PATH)
    return meetings


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Extract structured case records from agenda PDFs.")
    parser.add_argument("--limit", type=int, default=None, help="Extract only the first N agendas (smoke test).")
    parser.add_argument("--model", default=EXTRACT_MODEL)
    args = parser.parse_args()
    run(limit=args.limit, model=args.model)
