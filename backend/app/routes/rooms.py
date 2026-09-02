import random
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Participant, Room
from ..schemas import (
    CreateRoomResponse,
    JoinRoomRequest,
    JoinRoomResponse,
    ParticipantResponse,
    RoomResponse,
)

router = APIRouter(
    prefix="/api/rooms",
    tags=["rooms"],
)


def generate_room_code(db: Session) -> str:
    while True:
        code = str(random.randint(100000, 999999))

        existing_room = (
            db.query(Room)
            .filter(Room.room_code == code)
            .first()
        )

        if existing_room is None:
            return code


@router.post("", response_model=CreateRoomResponse)
def create_room(
    name: str,
    db: Session = Depends(get_db),
):
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty",
        )

    # Generate the room first
    room = Room(
        room_code=generate_room_code(db),
        host_id="",
        status="waiting",
    )

    db.add(room)
    db.flush()

    # Create the host participant
    host = Participant(
        room_id=room.id,
        name=name,
        is_host=True,
    )

    db.add(host)
    db.flush()

    room.host_id = host.id

    db.commit()

    db.refresh(room)
    db.refresh(host)

    return CreateRoomResponse(
        room_id=room.id,
        room_code=room.room_code,
        participant_id=host.id,
    )

@router.post(
    "/{room_code}/join",
    response_model=JoinRoomResponse,
)
def join_room(
    room_code: str,
    request: JoinRoomRequest,
    db: Session = Depends(get_db),
):
    room = (
        db.query(Room)
        .filter(Room.room_code == room_code)
        .first()
    )

    if room is None:
        raise HTTPException(
            status_code=404,
            detail="Room not found",
        )

    if room.status == "ended":
        raise HTTPException(
            status_code=400,
            detail="This meeting has already ended",
        )

    name = request.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty",
        )

    participant = Participant(
        room_id=room.id,
        name=name,
        is_host = False,
    )

    db.add(participant)
    db.commit()
    db.refresh(participant)

    return JoinRoomResponse(
        room_id=room.id,
        room_code=room.room_code,
        participant_id=participant.id,
    )


@router.get("/{room_code}", response_model=RoomResponse)
def get_room(room_code: str, db: Session = Depends(get_db)):
    room = db.query(Room).filter(Room.room_code == room_code).first()
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    return RoomResponse(
        room_id=room.id,
        room_code=room.room_code,
        host_id=room.host_id,
        status=room.status,
        participants=[
            ParticipantResponse(
                id=p.id,
                name=p.name,
                joined_at=p.joined_at,
                recording_status=p.recording_status,
            )
            for p in room.participants
        ],
        combined_audio_path=room.combined_audio_path,
        combined_audio_status=room.combined_audio_status,
    )