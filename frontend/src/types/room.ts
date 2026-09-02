export interface Participant {
  id: string;
  name: string;
  joined_at: string;
  recording_status?: "uploaded" | "processing" | "transcribing" | "transcribed" | "failed" | null;

}

export interface CreateRoomResponse {
  room_id: string;
  room_code: string;
  participant_id: string;
}

export interface JoinRoomResponse {
  room_id: string;
  room_code: string;
  participant_id: string;
}

export interface Room {
  room_id: string;
  room_code: string;
  host_id: string;
  status: "waiting" | "recording" | "ended";
  participants: Participant[];
  combined_audio_path?: string | null;
  combined_audio_status?: "none" | "processing" | "completed" | "failed" | null;
}