import type {
  CreateRoomResponse,
  JoinRoomResponse,
  Room,
} from "../types/room";

export interface TranscriptSegment {
  id: string;
  participant_id: string;
  participant_name: string;
  is_host: boolean;
  recording_id: string;

  start_time: number;
  end_time: number;

  absolute_start: number;
  absolute_end: number;

  meeting_start: number;
  meeting_end: number;

  text: string;
}

export interface MeetingTranscript {
  room_code: string;
  status: "waiting" | "processing" | "completed" | "failed";
  total_participants: number;
  total_recordings: number;
  completed_recordings: number;
  segments: TranscriptSegment[];
}

const API_URL = "";

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => null);

    throw new Error(
      error?.detail || "Something went wrong"
    );
  }

  return response.json();
}

export async function createRoom(name: string): Promise<CreateRoomResponse> {
  const response = await fetch(`${API_URL}/api/rooms?name=${encodeURIComponent(name)}`, {
    method: "POST",
  });

  return handleResponse<CreateRoomResponse>(response);
}

export async function joinRoom(
  roomCode: string,
  name: string
): Promise<JoinRoomResponse> {
  const response = await fetch(
    `${API_URL}/api/rooms/${roomCode}/join`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        name,
      }),
    }
  );

  return handleResponse<JoinRoomResponse>(response);
}

export async function getRoom(
  roomCode: string
): Promise<Room> {
  const response = await fetch(
    `${API_URL}/api/rooms/${roomCode}`
  );

  return handleResponse<Room>(response);
}


export async function getMeetingTranscript(
  roomCode: string
): Promise<MeetingTranscript> {
  const response = await fetch(
    `${API_URL}/api/rooms/${roomCode}/transcript`
  );

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => null);

    throw new Error(
      error?.detail ||
        "Failed to load meeting transcript"
    );
  }

  return response.json();
}