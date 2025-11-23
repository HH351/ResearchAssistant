"""LangGraph pipeline for PDF to Mindmap workflow.

This module defines the StateGraph workflow that orchestrates the complete
PDF to Mindmap transformation using a single-node architecture:

    PDF → MindmapAgent.run → JSON Mindmap

The single-node design simplifies implementation while maintaining
extensibility for future multi-node workflows.

Architecture:
    - Entry point: "mindmap" node
    - Node function: MindmapAgent.run(state) -> state
    - Exit point: "mindmap" node
    - State type: MindmapState (Pydantic model)

Usage:
    from paperreader.pipelines.pdf_to_mindmap import run_pipeline

    # Process PDF from URL or local file
    try:
        state = run_pipeline("https://example.com/paper.pdf")
        print(f"Success! Generated JSON mindmap: {state.mindmap_json}")
    except Exception as e:
        print(f"Error: {e}")
"""

import logging
from langgraph.graph import StateGraph

from paperreader.agents.state import MindmapState
from paperreader.agents.mindmap_agent import MindmapAgent
from paperreader.services.mineru import MinerUClient

logger = logging.getLogger(__name__)


def create_workflow() -> StateGraph:
    """Create and configure the LangGraph StateGraph workflow.

    Defines a single-node workflow with MindmapAgent orchestrating all steps.
    This architecture simplifies Phase 3 while enabling future expansion to
    multi-node graphs in Phase 4.

    Returns:
        Compiled StateGraph ready for invocation

    Example:
        >>> graph = create_workflow()
        >>> initial_state = MindmapState(pdf_source="https://example.com/paper.pdf")
        >>> final_state = graph.invoke(initial_state)
    """
    # Initialize workflow with MindmapState type
    workflow = StateGraph(MindmapState)

    # Create agent with real dependencies
    mineru_client = MinerUClient()
    agent = MindmapAgent(mineru_client=mineru_client)

    # Add single node: "mindmap" → MindmapAgent.run
    workflow.add_node("mindmap", agent.run)

    # Set entry and exit points
    workflow.set_entry_point("mindmap")
    workflow.set_finish_point("mindmap")

    # Compile graph
    graph = workflow.compile()
    logger.debug("LangGraph workflow compiled successfully")

    return graph


def run_pipeline(pdf_source: str) -> MindmapState:
    """Execute complete PDF to Mindmap pipeline.

    Convenience wrapper that creates initial state, invokes the compiled graph,
    and returns final state. This is the main entry point for external callers.

    Args:
        pdf_source: PDF source URL (http/https) or local file path

    Returns:
        Final MindmapState with all workflow fields populated

    Raises:
        Exception: If any step in the pipeline fails (MinerU errors, parsing errors, LLM errors)

    Example:
        >>> try:
        ...     state = run_pipeline("https://arxiv.org/pdf/2301.12345.pdf")
        ...     print(f"Success! Generated mindmap with {len(state.source_map)} nodes")
        ...     print(state.mindmap_json)
        ... except Exception as e:
        ...     print(f"Pipeline failed: {e}")
    """
    logger.info(f"Starting PDF to Mindmap pipeline: {pdf_source}")

    # Create initial state
    initial_state = MindmapState(pdf_source=pdf_source)

    # Create and invoke workflow
    graph = create_workflow()
    final_state_dict = graph.invoke(initial_state)

    # LangGraph returns dict, convert back to MindmapState
    final_state = MindmapState(**final_state_dict)

    logger.info("Pipeline execution completed")
    return final_state
