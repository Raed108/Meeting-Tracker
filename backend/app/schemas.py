from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CreateRoomResponse(BaseModel):
    room_id: str
    room_code: str
    participant_id: str


class JoinRoomRequest(BaseModel):
    name: str


class JoinRoomResponse(BaseModel):
    room_id: str
    room_code: str
    participant_id: str


class ParticipantResponse(BaseModel):
    id: str
    name: str
    joined_at: datetime
    recording_status: Optional[str] = None

    class Config:
        from_attributes = True


class RoomResponse(BaseModel):
    room_id: str
    room_code: str
    host_id: str
    status: str
    participants: list[ParticipantResponse]
    combined_audio_path: Optional[str] = None
    combined_audio_status: Optional[str] = "none"
    class Config:
        from_attributes = True