export type WebSocketMessage = {
  type: string;
  participant_id?: string;
  timestamp?: number;
  recording_start_at?: number;
  code?: string;
  message?: string;
};

export function leaveMeeting(
  socket: WebSocket
) {
  if (socket.readyState === WebSocket.OPEN) {
    socket.send(
      JSON.stringify({
        type: "leave_meeting",
      })
    );
  }
}

export function startWebSocketHeartbeat(
  socket: WebSocket
) {
  const sendPing = () => {
    if (
      socket.readyState === WebSocket.OPEN
    ) {
      socket.send(
        JSON.stringify({
          type: "ping",
        })
      );
    }
  };

  sendPing();

  const interval =
    window.setInterval(
      sendPing,
      10000
    );

  return () => {
    window.clearInterval(interval);
  };
}

export function createRoomWebSocket(
  roomCode: string,
  participantId: string,
  onMessage: (message: WebSocketMessage) => void,
  onOpen?: () => void,
  onClose?: () => void,
) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';

  const socket = new WebSocket(
    `${protocol}//${window.location.host}/ws/rooms/${roomCode}?participant_id=${participantId}`
  );

  socket.onopen = () => {
    console.log("WebSocket connected");

    onOpen?.();
  };

  socket.onmessage = (event) => {
    try {
      const message = JSON.parse(
        event.data
      ) as WebSocketMessage;

      onMessage(message);
    } catch (error) {
      console.error(
        "Failed to parse WebSocket message:",
        error
      );
    }
  };

  socket.onclose = () => {
    console.log("WebSocket disconnected");

    onClose?.();
  };

  socket.onerror = (error) => {
    console.error(
      "WebSocket error:",
      error
    );
  };

  return socket;
}