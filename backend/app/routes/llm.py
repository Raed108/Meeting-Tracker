from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from ..database import get_db
from ..models import Room
from ..services.llm_service import (
    generate_llm_response,
    get_meeting_transcript_text,
    get_available_actions,
)

router = APIRouter(
    prefix="/api/llm",
    tags=["llm"],
)


class LLMRequest(BaseModel):
    action: str  # "summarize", "correct", "action_items", "key_points", "sentiment"


class LLMResponse(BaseModel):
    success: bool
    action: Optional[str] = None
    result: Optional[str] = None
    error: Optional[str] = None


@router.get("/actions")
def get_actions():
    """Get all available LLM actions"""
    return {"actions": get_available_actions()}


@router.post("/{room_code}/generate", response_model=LLMResponse)
def generate_llm(
    room_code: str,
    request: LLMRequest,
    db: Session = Depends(get_db),
):
    # 1. Find the room
    room = db.query(Room).filter(Room.room_code == room_code).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    # 2. Check if meeting has ended
    if room.status != "ended":
        raise HTTPException(
            status_code=400,
            detail="Meeting must be ended to generate LLM responses"
        )

    # 3. Fetch all transcripts
    transcript_text = get_meeting_transcript_text(room.id, db)
    if not transcript_text:
        raise HTTPException(
            status_code=404,
            detail="No transcript found for this meeting"
        )

    # 4. Generate LLM response
    result = generate_llm_response(transcript_text, request.action)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error", "LLM generation failed"))
    
    return LLMResponse(
        success=True,
        action=result["action"],
        result=result["result"]
    )