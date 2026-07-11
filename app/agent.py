from langchain.agents import create_agent
from langchain.tools import tool
from langchain_classic.retrievers import ContextualCompressionRetriever
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langgraph.checkpoint.memory import InMemorySaver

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

SEARCH FIRST: For any Jersey City board or development question, call search_agendas before
answering or declining. Do not refuse without searching.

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
        tools=[search_agendas, tavily_tool],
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
        tools=[search_agendas, tavily_tool],
        system_prompt=AGENT_SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
    )
