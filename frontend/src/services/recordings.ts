const API_URL = "";

interface SpeechSegment {
  startTime: number;
  endTime: number;
}

export async function uploadRecording(
  roomCode: string,
  participantId: string,
  blob: Blob,
  segments: SpeechSegment[],
  startedAt: number,
  endedAt: number
) {
  const formData = new FormData();

  // Audio
  formData.append(
    "file",
    blob,
    `${participantId}.webm`
  );

  // VAD segments
  formData.append(
    "segments",
    JSON.stringify(segments)
  );

  // Recording timing
  formData.append(
    "started_at",
    startedAt.toString()
  );

  formData.append(
    "ended_at",
    endedAt.toString()
  );

  const response = await fetch(
    `${API_URL}/api/rooms/${roomCode}/recordings?participant_id=${encodeURIComponent(
      participantId
    )}`,
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    const error =
      await response.json().catch(
        () => null
      );

    throw new Error(
      error?.detail ||
        "Failed to upload recording"
    );
  }

  return response.json();
}