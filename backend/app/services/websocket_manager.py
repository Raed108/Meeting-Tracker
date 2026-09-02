from collections import defaultdict

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[
            str, 
            dict[str, WebSocket]
        ] = defaultdict(dict)

    async def connect(
        self,
        room_code: str,
        participant_id: str,
        websocket: WebSocket,
    ):
        await websocket.accept()

        self.active_connections[room_code][
            participant_id
        ] = websocket

    def disconnect(
        self,
        room_code: str,
        participant_id: str,
    ):
        room_connections = self.active_connections.get(
            room_code
        )

        if not room_connections:
            return

        room_connections.pop(participant_id, None)

        if not room_connections:
            self.active_connections.pop(room_code, None)

    async def send_to_participant(
        self,
        room_code: str,
        participant_id: str,
        message: dict,
    ):
        websocket = (
            self.active_connections
            .get(room_code, {})
            .get(participant_id)
        )

        if websocket:
            await websocket.send_json(message)

    async def broadcast(
        self,
        room_code: str,
        message: dict,
        exclude: str | None = None,
    ):
        connections = self.active_connections.get(
            room_code,
            {},
        )

        disconnected = []

        for participant_id, websocket in connections.items():
            if participant_id == exclude:
                continue

            try:
                await websocket.send_json(message)
            except Exception:
                disconnected.append(participant_id)

        for participant_id in disconnected:
            self.disconnect(
                room_code,
                participant_id,
            )


manager = ConnectionManager()