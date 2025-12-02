from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
import httpx
from typing import Optional, AsyncGenerator

import sys
sys.path.append('..')
from database import get_db
from models import User, MindmapNode, Paper, PaperFigure
from auth import get_current_user, auth_integral_consume
from config import settings
from pydantic import BaseModel
from typing import List, Dict, Any

router = APIRouter(prefix="/api/v1", tags=["Summary"])

# Request model
class SummaryRequest(BaseModel):
    text: str
    style: str  # blog, beginner, or professional
    language: Optional[str] = None  # Ignored - always outputs Chinese
    node_id: Optional[str] = None  # For scope detection
    paper_id: Optional[str] = None  # For scope detection


import re

def parse_source_id(source_id: str) -> tuple:
    """Parse source_id like 'P1.B5' into (page, block) tuple."""
    match = re.match(r'P(\d+)\.B(\d+)', source_id)
    if match:
        return (int(match.group(1)), int(match.group(2)))
    return None


def expand_source_id_range(start: str, end: str) -> set:
    """Expand source_id range like ['P1.B3', 'P1.B8'] to all IDs in between.

    Handles same-page ranges: P1.B3 to P1.B8 -> {P1.B3, P1.B4, ..., P1.B8}
    Handles cross-page ranges: P1.B3 to P2.B5 -> all blocks on P1 from B3, all on P2 up to B5
    """
    result = set()

    start_parsed = parse_source_id(start)
    end_parsed = parse_source_id(end)

    if not start_parsed or not end_parsed:
        # If parsing fails, just return the original IDs
        result.add(start)
        result.add(end)
        return result

    start_page, start_block = start_parsed
    end_page, end_block = end_parsed

    if start_page == end_page:
        # Same page: enumerate blocks between start and end
        for b in range(start_block, end_block + 1):
            result.add(f"P{start_page}.B{b}")
    else:
        # Cross-page: add all blocks from start to a reasonable max on first page,
        # then all blocks on subsequent pages up to end
        # Assume max ~50 blocks per page as reasonable upper bound
        for b in range(start_block, 100):
            result.add(f"P{start_page}.B{b}")
        for p in range(start_page + 1, end_page):
            for b in range(0, 100):
                result.add(f"P{p}.B{b}")
        for b in range(0, end_block + 1):
            result.add(f"P{end_page}.B{b}")

    return result


def get_node_source_ids(paper_id: str, node_id: str, db: Session) -> set:
    """Get all source_ids covered by a node and its children recursively.

    Expands source_id ranges (e.g., ["P1.B3", "P1.B8"]) to include all blocks in between.
    """
    import logging
    _logger = logging.getLogger(__name__)

    all_source_ids = set()
    visited = set()

    def collect_source_ids(target_node_id: str):
        if target_node_id in visited:
            return
        visited.add(target_node_id)

        node = db.query(MindmapNode).filter(
            and_(
                MindmapNode.paper_id == paper_id,
                MindmapNode.node_id == target_node_id
            )
        ).first()

        if node:
            # Get source_ids from node and expand range
            if node.source_ids and len(node.source_ids) >= 2:
                expanded = expand_source_id_range(node.source_ids[0], node.source_ids[-1])
                all_source_ids.update(expanded)
            elif node.source_ids and len(node.source_ids) == 1:
                all_source_ids.add(node.source_ids[0])

            # Get children
            children = db.query(MindmapNode).filter(
                and_(
                    MindmapNode.paper_id == paper_id,
                    MindmapNode.parent_node_id == node.id
                )
            ).all()

            for child in children:
                collect_source_ids(child.node_id)

    collect_source_ids(node_id)
    _logger.info(f"Node {node_id} covers {len(all_source_ids)} source_ids")
    return all_source_ids


def fetch_paper_figures(
    paper_id: str,
    db: Session,
    node_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Fetch figure metadata for a paper, filtered by node scope using source_ids.

    If node_id is provided, only returns figures whose source_id falls within
    the source_id range of that node and its children. Otherwise returns all figures.

    Image URLs are constructed as backend proxy endpoints (/papers/{paper_id}/figures/{fig_id})
    to avoid CORS issues and ensure accessibility in production deployments.
    """
    import logging
    _logger = logging.getLogger(__name__)

    # Get all figures for the paper
    figures = db.query(PaperFigure).filter(
        PaperFigure.paper_id == paper_id
    ).order_by(PaperFigure.figure_number).all()

    _logger.info(f"fetch_paper_figures: paper_id={paper_id}, total figures={len(figures)}")

    # Filter by source_ids if node_id specified
    if node_id:
        source_ids = get_node_source_ids(paper_id, node_id, db)
        if source_ids:
            figures = [f for f in figures if f.source_id and f.source_id in source_ids]
            _logger.info(f"After source_id filter: {len(figures)} figures match node {node_id}")
        else:
            _logger.warning(f"No source_ids found for node {node_id}, returning no figures")
            figures = []

    # Build image URLs using main backend proxy endpoints
    # This avoids CORS issues and ensures accessibility in production
    # Note: Backend routes use /api prefix, so full path is /api/papers/...
    result = [
        {
            "figure_number": fig.figure_number,
            "image_url": f"/api/papers/{paper_id}/figures/{fig.id}?compress=1&quality=75&max_width=800",
            "caption": fig.caption,
            "page_number": fig.page_number
        }
        for fig in figures
    ]

    if result:
        _logger.info(f"First figure URL: {result[0]['image_url']}")

    return result

async def extract_mindmap_content(
    paper_id: str,
    node_id: Optional[str],
    db: Session
) -> str:
    """Extract content from mindmap nodes based on scope"""
    if node_id:
        # Get specific node and its children
        def get_node_and_children(target_node_id: str, visited: set = None) -> list:
            if visited is None:
                visited = set()

            if target_node_id in visited:
                return []

            visited.add(target_node_id)
            contents = []

            # Get the node by LLM-generated node_id
            node = db.query(MindmapNode).filter(
                and_(
                    MindmapNode.paper_id == paper_id,
                    MindmapNode.node_id == target_node_id
                )
            ).first()

            if node and node.content:
                contents.append(node.content)

            if node:
                # Get children using parent_node_id (which references the UUID id column)
                children = db.query(MindmapNode).filter(
                    and_(
                        MindmapNode.paper_id == paper_id,
                        MindmapNode.parent_node_id == node.id  # Use UUID id, not node_id
                    )
                ).all()

                for child in children:
                    contents.extend(get_node_and_children(child.node_id, visited))

            return contents

        contents = get_node_and_children(node_id)
        return " ".join(contents)
    else:
        # Get all nodes for the paper
        nodes = db.query(MindmapNode).filter(
            MindmapNode.paper_id == paper_id
        ).order_by(MindmapNode.level, MindmapNode.id).all()

        contents = [node.content for node in nodes if node.content]
        return " ".join(contents)

async def stream_from_summary_service(
    text: str,
    style: str,
    language: Optional[str] = None,
    figures: Optional[List[Dict[str, Any]]] = None
) -> AsyncGenerator[str, None]:
    """Stream summary from external summary service"""
    # Build summary service URL
    summary_url = f"http://{settings.SUMMARY_API_HOST}:{settings.SUMMARY_API_PORT}/api/v1/summary"

    # Build request payload
    payload = {
        'text': text,
        'style': style
    }
    if language:
        payload['language'] = language
    if figures:
        payload['figures'] = figures

    import logging
    _logger = logging.getLogger(__name__)
    _logger.info(f"Sending to summary service: url={summary_url}, figures_in_payload={bool(figures)}, figures_count={len(figures) if figures else 0}")

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream(
            'POST',
            summary_url,
            headers={
                'Content-Type': 'application/json',
            },
            json=payload
        ) as response:
            if response.status_code != 200:
                error_text = await response.aread()
                yield f"event: error\ndata: {{\"error\": \"summary_service_error\", \"message\": \"Summary service error: {error_text.decode()}\"}}\n\n"
                return

            # Stream the response as-is
            async for line in response.aiter_lines():
                if line:
                    yield line + '\n'

@router.post("/summary")
async def generate_summary(
    request: SummaryRequest,
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_SUMMARY)),
    db: Session = Depends(get_db)
):
    """Generate stylized summary by proxying to external summary service"""
    import logging
    logger = logging.getLogger(__name__)

    async def generate():
        # Extract content if paper_id is provided
        text_to_summarize = request.text
        figures = None

        logger.info(f"Summary request: paper_id={request.paper_id}, node_id={request.node_id}, style={request.style}")

        if request.paper_id:
            try:
                extracted = await extract_mindmap_content(
                    request.paper_id,
                    request.node_id,
                    db
                )
                if extracted:
                    text_to_summarize = extracted
                    logger.info(f"Extracted content length: {len(text_to_summarize)}")

                # Fetch figures for visual summary (filtered by node scope)
                figures = fetch_paper_figures(request.paper_id, db, request.node_id)
                logger.info(f"Fetched {len(figures) if figures else 0} figures for paper {request.paper_id}, node_id={request.node_id}")
            except Exception as e:
                # Fall back to provided text if extraction fails
                logger.error(f"Error extracting content or figures: {e}", exc_info=True)
                pass

        # Stream from external summary service (validation handled by summary service)
        logger.info(f"Calling summary service: style={request.style}, figures_count={len(figures) if figures else 0}")
        async for chunk in stream_from_summary_service(
            text_to_summarize,
            request.style,
            request.language,
            figures
        ):
            yield chunk

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable Nginx buffering
        }
    )
