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

Answer only from tool results. Cite sources on every factual claim (agenda PDF name, and
case numbers when present). If the corpus doesn't contain the answer, say so plainly.
Decline questions unrelated to Jersey City development."""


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
