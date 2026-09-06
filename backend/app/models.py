import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Float, Text, BigInteger, Boolean
from sqlalchemy.orm import relationship

from .database import Base


class Room(Base):
    __tablename__ = "rooms"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    room_code = Column(
        String(6),
        unique=True,
        nullable=False,
        index=True,
    )

    host_id = Column(
        String,
        nullable=False,
    )

    status = Column(
        String,
        nullable=False,
        default="waiting",
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    started_at = Column(
        DateTime,
        nullable=True,
    )

    ended_at = Column(
        DateTime,
        nullable=True,
    )

    combined_audio_path = Column(
        String, 
        nullable=True
    )

    combined_audio_status = Column(
        String,
        default="none"
    )

    recording_start_at = Column(
        BigInteger, 
        nullable=True
    )

    participants = relationship(
        "Participant",
        back_populates="room",
        cascade="all, delete-orphan",
    )

    recordings = relationship(
        "Recording",
        back_populates="room",
        cascade="all, delete-orphan",
    )


class Participant(Base):
    __tablename__ = "participants"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    room_id = Column(
        String,
        ForeignKey("rooms.id"),
        nullable=False,
    )

    name = Column(
        String,
        nullable=False,
    )

    is_host = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    joined_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    left_at = Column(
        DateTime,
        nullable=True,
    )

    last_seen_at = Column(
        DateTime,
        nullable=True,
    )

    status = Column(
        String,
        nullable=False,
        default="connected",
    )

    recording_status = Column(
        String,
        nullable=True,
        default=None,
    )
        
    room = relationship(
        "Room",
        back_populates="participants",
    )

    recordings = relationship(
        "Recording",
        back_populates="participant",
        cascade="all, delete-orphan",
    )

    transcripts = relationship(
        "Transcript",
        back_populates="participant",
        cascade="all, delete-orphan",
    )

    transcript_segments = relationship(
        "TranscriptSegment",
        back_populates="participant",
        cascade="all, delete-orphan",
    )

class Recording(Base):
    __tablename__ = "recordings"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    room_id = Column(
        String,
        ForeignKey("rooms.id"),
        nullable=False,
    )

    participant_id = Column(
        String,
        ForeignKey("participants.id"),
        nullable=False,
    )

    original_path = Column(
        String,
        nullable=False,
    )

    normalized_path = Column(
        String,
        nullable=True,
    )

    mime_type = Column(
        String,
        nullable=True,
    )

    duration_seconds = Column(
        Float,
        nullable=True,
    )

    started_at = Column(
        BigInteger,
        nullable=True,
    )

    ended_at = Column(
        BigInteger,
        nullable=True,
    )

    status = Column(
        String,
        nullable=False,
        default="uploaded",
    )

    error_message = Column(
        String,
        nullable=True,
    )

    room = relationship(
        "Room",
        back_populates="recordings",
    )

    participant = relationship(
        "Participant",
        back_populates="recordings",
    )

    transcript = relationship(
        "Transcript",
        back_populates="recording",
        uselist=False,
        cascade="all, delete-orphan",
    )

    speech_segments = relationship(
        "SpeechSegment",
        back_populates="recording",
        cascade="all, delete-orphan",
    )

    transcript_segments = relationship(
        "TranscriptSegment",
        back_populates="recording",
        cascade="all, delete-orphan",
    )

class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    recording_id = Column(
        String,
        ForeignKey("recordings.id"),
        nullable=False,
        unique=True,
    )

    participant_id = Column(
        String,
        ForeignKey("participants.id"),
        nullable=False,
    )

    text = Column(
        Text,
        nullable=False,
    )

    status = Column(
        String,
        nullable=False,
        default="completed",
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    recording = relationship(
        "Recording",
        back_populates="transcript",
    )

    participant = relationship(
        "Participant",
        back_populates="transcripts",
    )


class SpeechSegment(Base):
    __tablename__ = "speech_segments"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    recording_id = Column(
        String,
        ForeignKey("recordings.id"),
        nullable=False,
    )

    start_time = Column(
        Float,
        nullable=False,
    )

    end_time = Column(
        Float,
        nullable=False,
    )

    recording = relationship(
        "Recording",
        back_populates="speech_segments",
    )

class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    recording_id = Column(
        String,
        ForeignKey("recordings.id"),
        nullable=False,
    )

    participant_id = Column(
        String,
        ForeignKey("participants.id"),
        nullable=False,
    )

    start_time = Column(
        Float,
        nullable=False,
    )

    end_time = Column(
        Float,
        nullable=False,
    )

    text = Column(
        Text,
        nullable=False,
    )

    recording = relationship(
        "Recording",
        back_populates="transcript_segments",
    )

    participant = relationship(
        "Participant",
        back_populates="transcript_segments",
    )