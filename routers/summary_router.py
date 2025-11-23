from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
import httpx
from typing import Optional, AsyncGenerator

import sys
sys.path.append('..')
from database import get_db
from models import User, MindmapNode
from auth import get_current_user, auth_integral_consume
from config import settings
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1", tags=["Summary"])

# Request model
class SummaryRequest(BaseModel):
    text: str
    style: str  # blog, beginner, or professional
    language: Optional[str] = None  # zh or en, auto-detect if not specified
    node_id: Optional[str] = None  # For scope detection
    paper_id: Optional[str] = None  # For scope detection

async def extract_mindmap_content(
    paper_id: str,
    node_id: Optional[str],
    db: Session
) -> str:
    """Extract content from mindmap nodes based on scope"""
    if node_id:
        # Get specific node and its children
        def get_node_and_children(node_id: str, visited: set = None) -> list:
            if visited is None:
                visited = set()

            if node_id in visited:
                return []

            visited.add(node_id)
            contents = []

            # Get the node
            node = db.query(MindmapNode).filter(
                and_(
                    MindmapNode.paper_id == paper_id,
                    MindmapNode.node_id == node_id
                )
            ).first()

            if node and node.content:
                contents.append(node.content)

            # Get children
            children = db.query(MindmapNode).filter(
                and_(
                    MindmapNode.paper_id == paper_id,
                    MindmapNode.parent_id == node_id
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
    language: Optional[str] = None
) -> AsyncGenerator[str, None]:
    """Stream summary from external summary service"""
    # Build summary service URL
    summary_url = f"http://{settings.SUMMARY_API_HOST}:{settings.SUMMARY_API_PORT}/api/v1/summary"

    # Build request payload - only include language if provided
    payload = {
        'text': text,
        'style': style
    }
    if language:
        payload['language'] = language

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
    auth_result: dict = Depends(auth_integral_consume(event_value=5)),
    db: Session = Depends(get_db)
):
    """Generate stylized summary by proxying to external summary service"""
    async def generate():
        # Extract content if paper_id is provided
        text_to_summarize = request.text
        if request.paper_id:
            try:
                extracted = await extract_mindmap_content(
                    request.paper_id,
                    request.node_id,
                    db
                )
                if extracted:
                    text_to_summarize = extracted
            except Exception as e:
                # Fall back to provided text if extraction fails
                pass

        # Stream from external summary service (validation handled by summary service)
        async for chunk in stream_from_summary_service(
            text_to_summarize,
            request.style,
            request.language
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
