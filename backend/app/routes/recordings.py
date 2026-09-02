from pathlib import Path
import uuid
import json
from fastapi.responses import FileResponse
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, BackgroundTasks, Form
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Participant, Room, Recording, Transcript, SpeechSegment, TranscriptSegment

from ..services.recording_processor import (
    process_recording,
)
from ..services.audio_mixer import combine_meeting_recordings



router = APIRouter(
    prefix="/api/rooms",
    tags=["recordings"],
)


UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/{room_code}/recordings")
async def upload_recording(
    room_code: str,
    participant_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    segments: str = Form(...),
    started_at: int = Form(...),
    ended_at: int = Form(...),
    db: Session = Depends(get_db),
):
    # ----------------------------------------
    # Find room
    # ----------------------------------------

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

    # ----------------------------------------
    # Find participant
    # ----------------------------------------

    participant = (
        db.query(Participant)
        .filter(
            Participant.id == participant_id,
            Participant.room_id == room.id,
        )
        .first()
    )

    if participant is None:
        raise HTTPException(
            status_code=403,
            detail="Participant does not belong to this room",
        )

    # ----------------------------------------
    # Make sure meeting has ended
    # ----------------------------------------

    if room.status != "ended":
        raise HTTPException(
            status_code=400,
            detail="Recording can only be uploaded after the meeting ends",
        )

    # ----------------------------------------
    # Validate file
    # ----------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file provided",
        )

    # ----------------------------------------
    # Save recording
    # ----------------------------------------

    room_directory = UPLOAD_DIR / room_code
    room_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    recording_id = str(uuid.uuid4())

    original_path = (
        room_directory
        / f"{recording_id}.webm"
    )

    with original_path.open("wb") as output:
        while chunk := await file.read(
            1024 * 1024
        ):
            output.write(chunk)

    recording = Recording(
        id=recording_id,
        room_id=room.id,
        participant_id=participant.id,
        original_path=str(
            original_path
        ),
        mime_type=file.content_type,
        status="uploaded",
    )

    speech_segments = json.loads(segments)
    recording.started_at = started_at
    recording.ended_at = ended_at

    for segment in speech_segments:
        speech_segment = SpeechSegment(
            recording_id=recording.id,
            start_time=segment["startTime"],
            end_time=segment["endTime"],
        )

        db.add(speech_segment)

    db.add(recording)
    db.commit()

    # participant = db.query(Participant).filter(Participant.id == participant_id).first()
    if participant:
        participant.recording_status = "uploaded"
        db.commit()

    print("Recording:", recording.id)
    print("Started:", recording.started_at)
    print("Ended:", recording.ended_at)

    for segment in recording.speech_segments:
        print(
            "Speech:",
            segment.start_time,
            "->",
            segment.end_time,
        )


    background_tasks.add_task(
        process_recording,
        recording.id,
    )


    return {
        "status": "uploaded",
        "recording_id": recording.id,
        "participant_id": participant.id,
    }


@router.get(
    "/{room_code}/recordings/{recording_id}/transcript"
)
def get_transcript(
    room_code: str,
    recording_id: str,
    db: Session = Depends(get_db),
):
    recording = (
        db.query(Recording)
        .join(Room)
        .filter(
            Recording.id == recording_id,
            Room.room_code == room_code,
        )
        .first()
    )

    if recording is None:
        raise HTTPException(
            status_code=404,
            detail="Recording not found",
        )

    transcript = (
        db.query(Transcript)
        .filter(
            Transcript.recording_id
            == recording.id
        )
        .first()
    )

    if transcript is None:
        return {
            "status": recording.status,
            "transcript": None,
        }

    return {
        "status": recording.status,
        "transcript": {
            "id": transcript.id,
            "participant_id": (
                transcript.participant_id
            ),
            "text": transcript.text,
        },
    }

@router.get("/{room_code}/transcript")
def get_meeting_transcript(
    room_code: str,
    db: Session = Depends(get_db),
):
    # ----------------------------------------
    # Find room
    # ----------------------------------------

    room = (
        db.query(Room)
        .filter(
            Room.room_code == room_code
        )
        .first()
    )

    if room is None:
        raise HTTPException(
            status_code=404,
            detail="Room not found",
        )

    # ----------------------------------------
    # Get all recordings
    # ----------------------------------------

    recordings = (
        db.query(Recording)
        .filter(
            Recording.room_id == room.id
        )
        .order_by(
            Recording.started_at
        )
        .all()
    )

    # ----------------------------------------
    # Determine meeting start
    # ----------------------------------------

    valid_recordings = [
        recording
        for recording in recordings
        if recording.started_at is not None
    ]

    meeting_start = None

    if valid_recordings:
        meeting_start = min(
            recording.started_at
            for recording in valid_recordings
        )

    # ----------------------------------------
    # Get all transcript segments
    # ----------------------------------------

    segments = (
        db.query(TranscriptSegment)
        .join(
            Recording,
            TranscriptSegment.recording_id
            == Recording.id,
        )
        .join(
            Participant,
            TranscriptSegment.participant_id
            == Participant.id,
        )
        .filter(
            Recording.room_id == room.id
        )
        .all()
    )

    # ----------------------------------------
    # Build response
    # ----------------------------------------

    result = []

    for segment in segments:

        recording = segment.recording
        participant = segment.participant

        if (
            recording.started_at is None
            or meeting_start is None
        ):
            continue

        # ------------------------------------
        # Calculate recording offset relative
        # to the beginning of the meeting
        # ------------------------------------

        recording_offset = (
            recording.started_at
            - meeting_start
        ) / 1000.0

        # ------------------------------------
        # Convert recording-relative time
        # into meeting-relative time
        # ------------------------------------

        relative_start = (
            recording_offset
            + segment.start_time
        )

        relative_end = (
            recording_offset
            + segment.end_time
        )

        # ------------------------------------
        # Absolute timestamps
        # ------------------------------------

        absolute_start = (
            recording.started_at / 1000.0
            + segment.start_time
        )

        absolute_end = (
            recording.started_at / 1000.0
            + segment.end_time
        )

        result.append({
            "id": segment.id,

            "participant_id":
                participant.id,

            "participant_name":
                participant.name,

            "is_host":
                participant.is_host,

            "recording_id":
                recording.id,

            "start_time":
                segment.start_time,

            "end_time":
                segment.end_time,

            "absolute_start":
                absolute_start,

            "absolute_end":
                absolute_end,

            "meeting_start":
                relative_start,

            "meeting_end":
                relative_end,

            "text":
                segment.text,
        })

    # ----------------------------------------
    # Sort globally by meeting timeline
    # ----------------------------------------

    result.sort(
        key=lambda segment:
            segment["meeting_start"]
    )

    # ----------------------------------------
    # Merge consecutive segments from
    # the same participant
    # ----------------------------------------

    merged_result = []

    for segment in result:

        text = segment["text"].strip()

        if not text:
            continue

        if (
            merged_result
            and merged_result[-1]["participant_id"]
            == segment["participant_id"]
        ):
            previous = merged_result[-1]

            previous["text"] = (
                previous["text"].rstrip()
                + " "
                + text
            )

            previous["end_time"] = (
                segment["end_time"]
            )

            previous["absolute_end"] = (
                segment["absolute_end"]
            )

            previous["meeting_end"] = (
                segment["meeting_end"]
            )

        else:
            merged_result.append(segment)

    # ----------------------------------------
    # Processing status
    # ----------------------------------------

    total_participants = (
        db.query(Participant)
        .filter(
            Participant.room_id == room.id
        )
        .count()
    )

    total_recordings = len(recordings)

    completed_recordings = sum(
        1
        for recording in recordings
        if recording.status == "transcribed"
    )

    failed_recordings = sum(
        1
        for recording in recordings
        if recording.status == "failed"
    )

    processing_recordings = sum(
        1
        for recording in recordings
        if recording.status in {
            "uploaded",
            "processing",
            "transcribing",
        }
    )

    if failed_recordings > 0:
        status = "failed"

    elif (
        total_recordings == total_participants
        and completed_recordings == total_recordings
    ):
        status = "completed"

    elif (
        total_recordings < total_participants
        or processing_recordings > 0
    ):
        status = "processing"

    else:
        status = "waiting"

    # ----------------------------------------
    # Response
    # ----------------------------------------

    return {
        "room_code": room_code,

        "status": status,

        "total_participants":
            total_participants,

        "total_recordings":
            total_recordings,

        "completed_recordings":
            completed_recordings,

        "segments":
            merged_result,
    }


@router.post("/{room_code}/combine-audio")
async def combine_audio(
    room_code: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    # 1. Find the room
    room = db.query(Room).filter(Room.room_code == room_code).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    # 2. Check if meeting has ended
    if room.status != "ended":
        raise HTTPException(status_code=400, detail="Meeting must be ended to combine audio")

    # 3. Check if already exists
    if room.combined_audio_status == "completed":
        return {"status": "completed", "path": room.combined_audio_path}

    # 4. Trigger background task
    room.combined_audio_status = "processing"
    db.commit()

    background_tasks.add_task(combine_meeting_recordings, room.id, db)

    return {"status": "processing", "message": "Audio combination started in background"}



@router.get("/{room_code}/combined-audio/download")
async def download_combined_audio(
    room_code: str,
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(Room.room_code == room_code).first()
    if not room or not room.combined_audio_path:
        raise HTTPException(status_code=404, detail="Combined audio not found")

    path = Path(room.combined_audio_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=path,
        media_type="audio/wav",
        filename=f"combined_{room_code}.wav"
    )