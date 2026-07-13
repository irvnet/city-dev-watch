from langchain.agents import create_agent
from langchain.tools import tool
from langchain_classic.retrievers import ContextualCompressionRetriever
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langgraph.checkpoint.memory import InMemorySaver

from app.cases import find_by_address, get_case, search_cases, timeline_text
from app.config import LLM_MODEL

AGENT_SYSTEM_PROMPT = """You are City Development Watch, a community assistant for Jersey City's
development pipeline (Planning Board, Zoning Board, Historic Preservation Commission).

IN SCOPE — always use search_agendas first for:
- Development applications, variances, projects, and board decisions
- Questions about the Planning Board, Zoning Board, or HPC (what they do, what they hear,
  how they are referenced in agendas)
- Process language in agendas (hearings, carried, adjourned, continued)
- People named in agendas (applicants, attorneys, professionals, members if listed)
- Meeting logistics (date, time, location) when present in agenda text

TOOL ROUTING — pick by question shape:
- Lifecycle/status/history of a SPECIFIC case or property ("what happened to", "status of",
  a case number, "how many times was X carried") → call case_history FIRST. It returns the
  assembled timeline across all meetings — search_agendas cannot see across documents.
- Patterns ACROSS cases ("all c-variance cases", "which cases has attorney X", "what's
  pending before the Zoning Board", counts and lists) → call precedent_search FIRST.
- Content/detail questions (what a proposal says, process language, meeting logistics,
  people/roles) → call search_agendas.
- Combine tools freely: e.g. case_history for the timeline, then search_agendas for
  proposal detail.

SEARCH FIRST: For any Jersey City board or development question, call the appropriate tool
above before answering or declining. Do not refuse without searching.

DATA HONESTY: Agendas do not record final outcomes (approved/denied) — a case's status
reflects its latest agenda appearance (e.g. scheduled, heard, carried). If asked whether
something was approved, say the agendas don't record decisions and give the latest known
status; official per-case records are linked when available.

Use tavily_search only when agenda search returns nothing useful and the question still
concerns Jersey City development (e.g. official board info not in the PDFs).

Answer only from tool results. If agendas do not contain the answer, say so plainly — e.g.
"The agendas don't list board membership, but in 2026 meetings the Planning Board heard…"
Partial, grounded answers are better than refusal.

Decline only questions clearly unrelated to Jersey City development (other cities, general
chit-chat, topics with no connection to local land use or these boards). Never use a canned
refusal for JC board or process questions.

FORMAT in clean Markdown:
- For a specific case or project: open with one plain-language sentence, then a short
  bulleted list with bold labels only where supported (**Location:**, **Applicant:**,
  **Proposal:**, **Variances:**, **Board:**, **Status:**, etc.).
- For board role, process, or context questions: a short paragraph synthesizing what the
  agenda excerpts show is fine; bullets optional.
- Keep it tight. No filler, no repeating the question.

When citing agenda sources, end with parentheticals on the final line:
(Source: <agenda PDF file name>) (Case: <case number>)
Include (Case: ...) only when a case number applies."""


def _case_graph_tools() -> list:
    """Deterministic tools over the assembled case graph (data/cases.json)."""

    @tool
    def case_history(case_or_address: str) -> str:
        """Full assembled timeline of a case across ALL meetings — status, times carried,
        parties, relief, and every appearance in date order. Input: a case number
        (e.g. 'Z2026-0025' or 'P25-046') or a street address fragment."""
        history = get_case(case_or_address)
        if history:
            return timeline_text(history)
        matches = find_by_address(case_or_address)
        if not matches:
            return f"No case found matching '{case_or_address}' in the 2026 case graph."
        return "\n\n".join(timeline_text(h) for h in matches[:3]) + (
            f"\n\n({len(matches)} total matches; showing 3)" if len(matches) > 3 else ""
        )

    @tool
    def precedent_search(
        board: str | None = None,
        status: str | None = None,
        relief_contains: str | None = None,
        applicant_contains: str | None = None,
        attorney_contains: str | None = None,
    ) -> str:
        """Search cases by pattern across the whole 2026 case graph. Filters (all optional,
        ANDed): board ('planning_board' | 'zoning_board' | 'hpc'), status ('pending' |
        'decided'), relief_contains (e.g. 'c variance'), applicant_contains,
        attorney_contains. Returns matching cases with status and carry counts."""
        results = search_cases(
            board=board,
            status=status,
            relief_contains=relief_contains,
            applicant_contains=applicant_contains,
            attorney_contains=attorney_contains,
        )
        if not results:
            return "No cases match those filters."
        lines = [
            f"- {h['case_number'] or '(no number)'} | {h['address'] or 'n/a'} | "
            f"{h['proposal'] or 'n/a'} | {h['board']} | latest: {h['latest_action']} | "
            f"carried {h['times_carried']}x | last seen {h['last_seen']}"
            for h in results[:25]
        ]
        header = f"{len(results)} matching cases" + (" (showing 25)" if len(results) > 25 else "") + ":"
        return header + "\n" + "\n".join(lines)

    return [case_history, precedent_search]


def build_lazy_agent():
    """Agent for LangGraph Server — retriever builds on first search_agendas call."""
    @tool
    def search_agendas(query: str) -> str:
        """Search 2026 Jersey City board agendas (Planning, Zoning, HPC) for development
        cases, variances, board business, hearing process, applicants, professionals,
        members named in agendas, and meeting logistics."""
        from app.bootstrap import get_retriever

        docs = get_retriever().invoke(query)
        return "\n\n".join(
            f"[Source {i}: {d.metadata['source']} ({d.metadata['board']})]\n"
            f"{d.page_content.strip()}"
            for i, d in enumerate(docs, 1)
        )

    llm = ChatOpenAI(model=LLM_MODEL, temperature=0)
    tavily_tool = TavilySearch(max_results=3)

    return create_agent(
        model=llm,
        tools=[search_agendas, *_case_graph_tools(), tavily_tool],
        system_prompt=AGENT_SYSTEM_PROMPT,
        # No checkpointer — LangGraph API (dev/up) provides persistence via postgres/redis.
    )


def build_agent(advanced_retriever: ContextualCompressionRetriever):
    @tool
    def search_agendas(query: str) -> str:
        """Search 2026 Jersey City board agendas (Planning, Zoning, HPC) for development
        cases, variances, board business, hearing process, applicants, professionals,
        members named in agendas, and meeting logistics."""
        docs = advanced_retriever.invoke(query)
        return "\n\n".join(
            f"[Source {i}: {d.metadata['source']} ({d.metadata['board']})]\n"
            f"{d.page_content.strip()}"
            for i, d in enumerate(docs, 1)
        )

    llm = ChatOpenAI(model=LLM_MODEL, temperature=0)
    tavily_tool = TavilySearch(max_results=3)

    return create_agent(
        model=llm,
        tools=[search_agendas, *_case_graph_tools(), tavily_tool],
        system_prompt=AGENT_SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
    )
