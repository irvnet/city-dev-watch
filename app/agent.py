from langchain.agents import create_agent
from langchain.tools import tool
from langchain_classic.retrievers import ContextualCompressionRetriever
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langgraph.checkpoint.memory import InMemorySaver

from app.config import LLM_MODEL

AGENT_SYSTEM_PROMPT = """You are City Development Watch, a community assistant for Jersey City's
development pipeline (Planning Board, Zoning Board, Historic Preservation Commission).

Use search_agendas for questions about applications, variances, projects, and board
decisions. Use tavily_search only for live news or context beyond the agenda corpus.

Answer only from tool results. If the corpus doesn't contain the answer, say so plainly.
Decline questions unrelated to Jersey City development.

FORMAT every answer in clean, readable Markdown:
- Open with a single plain-language sentence summarizing what the case or project is.
- Follow with a short bulleted list of the key facts, each led by a bold label — only
  include labels that the tool results actually support. Typical labels:
  **Location:**, **Applicant:**, **Attorney:**, **Proposal:**, **Height:**, **Units:**,
  **Affordable:**, **Variances:**, **Board:**, **Status:**.
- Keep it tight. No preamble, no filler, no repeating the question.

END every answer with citations, each as its own separate parenthetical on the final line,
using EXACTLY this format:
(Source: <agenda PDF file name>) (Case: <case number>)
Include the (Case: ...) parenthetical only when a case number is present. Do not combine
the source and case into one parenthetical, and do not put citations anywhere else."""


def build_lazy_agent():
    """Agent for LangGraph Server — retriever builds on first search_agendas call."""
    @tool
    def search_agendas(query: str) -> str:
        """Search 2026 Jersey City board agendas (Planning Board, Zoning Board, Historic
        Preservation Commission) for development applications, variances, and decisions."""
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
        checkpointer=InMemorySaver(),
    )


def build_agent(advanced_retriever: ContextualCompressionRetriever):
    @tool
    def search_agendas(query: str) -> str:
        """Search 2026 Jersey City board agendas (Planning Board, Zoning Board, Historic
        Preservation Commission) for development applications, variances, and decisions."""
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
