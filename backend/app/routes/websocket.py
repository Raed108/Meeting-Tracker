from datetime import datetime
import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Participant, Room
from ..services.websocket_manager import manager

import time

router = APIRouter()

DISCONNECT_GRACE_PERIOD = 30

@router.websocket("/ws/rooms/{room_code}")
async def room_websocket(
    websocket: WebSocket,
    room_code: str,
    participant_id: str,
):
    db: Session = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Validate the room
        # --------------------------------------------------

        room = (
            db.query(Room)
            .filter(Room.room_code == room_code)
            .first()
        )

        if room is None:
            await websocket.close(code=4004)
            return

        # --------------------------------------------------
        # 2. Validate the participant
        # --------------------------------------------------

        participant = (
            db.query(Participant)
            .filter(
                Participant.id == participant_id,
                Participant.room_id == room.id,
            )
            .first()
        )

        if participant is None:
            await websocket.close(code=4003)
            return

        # --------------------------------------------------
        # 3. Don't allow connections to ended meetings
        # --------------------------------------------------

        if room.status == "ended":
            await websocket.close(code=4005)
            return

        # --------------------------------------------------
        # 4. Connect participant
        # --------------------------------------------------

        await manager.connect(
            room_code,
            participant_id,
            websocket,  
        )

        participant.status = "connected"
        participant.last_seen_at = datetime.utcnow()

        db.commit()

        # --------------------------------------------------
        # 5. Tell everyone else that someone joined
        # --------------------------------------------------

        await manager.broadcast(
            room_code,
            {
                "type": "participant_connected",
                "participant_id": participant_id,
            },
            exclude=participant_id,
        )

        # --------------------------------------------------
        # 6. Listen for WebSocket messages
        # --------------------------------------------------

        while True:
            message = await websocket.receive_json()

            message_type = message.get("type")

            # ==============================================
            # START MEETING
            # ==============================================

            if message_type == "start_meeting":

                # Only the host can start the meeting
                if participant_id != room.host_id:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "NOT_HOST",
                            "message": (
                                "Only the host can start "
                                "the meeting."
                            ),
                        }
                    )
                    continue

                # Meeting must still be waiting
                if room.status != "waiting":
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "INVALID_STATE",
                            "message": (
                                "The meeting has already "
                                "started or ended."
                            ),
                        }
                    )
                    continue




                recording_start_at = (
                    int(time.time() * 1000) + 1500
                )

                # Update database
                room.status = "recording"
                room.started_at = datetime.utcnow()
                room.recording_start_at = recording_start_at

                db.commit()

                # Notify everyone
                await manager.broadcast(
                    room_code,
                    {
                        "type": "meeting_started",
                        "timestamp": recording_start_at,
                    },
                )

            # ==============================================
            # END MEETING
            # ==============================================

            elif message_type == "end_meeting":

                # Only the host can end the meeting
                if participant_id != room.host_id:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "NOT_HOST",
                            "message": (
                                "Only the host can end "
                                "the meeting."
                            ),
                        }
                    )
                    continue

                # Meeting must currently be recording
                if room.status != "recording":
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "INVALID_STATE",
                            "message": (
                                "The meeting is not "
                                "currently recording."
                            ),
                        }
                    )
                    continue

                # Update database
                room.status = "ended"
                room.ended_at = datetime.utcnow()

                db.commit()

                # Notify everyone
                await manager.broadcast(
                    room_code,
                    {
                        "type": "meeting_ended",
                        "timestamp": message.get(
                            "timestamp"
                        ),
                    },
                )


            # ==============================================
            # LEAVE MEETING
            #===============================================

            elif message_type == "leave_meeting":

                participant.status = "left"
                participant.left_at = datetime.utcnow()
                participant.last_seen_at = datetime.utcnow()

                db.commit()

                manager.disconnect(
                    room_code,
                    participant_id,
                )

                await manager.broadcast(
                    room_code,
                    {
                        "type": "participant_left",
                        "participant_id": participant_id,
                    },
                    exclude=participant_id,
                )

                await websocket.close()
                return

            # ==============================================
            # PING
            # ==============================================

            elif message_type == "ping":

                participant.last_seen_at = datetime.utcnow()

                db.commit()

                await websocket.send_json(
                    {
                        "type": "pong"
                    }
                )

            # ==============================================
            # UNKNOWN MESSAGE
            # ==============================================

            else:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "UNKNOWN_MESSAGE",
                        "message": (
                            "Unknown WebSocket message type."
                        ),
                    }
                )

    except WebSocketDisconnect:

        manager.disconnect(
            room_code,
            participant_id,
        )

        db.close()

        asyncio.create_task(
            handle_delayed_disconnect(
                room_code,
                participant_id,
            )
        )

        return

    finally:
        db.close()

async def handle_delayed_disconnect(
    room_code: str,
    participant_id: str,
):
    await asyncio.sleep(
        DISCONNECT_GRACE_PERIOD
    )

    # Participant may have reconnected
    if (
        participant_id
        in manager.active_connections.get(
            room_code,
            {},
        )
    ):
        return

    db = SessionLocal()

    try:
        participant = (
            db.query(Participant)
            .filter(
                Participant.id == participant_id
            )
            .first()
        )

        if participant is None:
            return

        # Someone else may have updated it
        if participant.status == "left":
            return

        participant.status = "disconnected"
        participant.last_seen_at = (
            datetime.utcnow()
        )

        db.commit()

        await manager.broadcast(
            room_code,
            {
                "type": "participant_disconnected",
                "participant_id": participant_id,
            },
        )

    finally:
        db.close()