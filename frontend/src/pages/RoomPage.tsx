import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  useNavigate,
  useParams,
} from "react-router-dom";

import { getMeetingTranscript, type TranscriptSegment } from '../services/api';

import ParticipantList from "../components/ParticipantList";
import { getRoom } from "../services/api";
import {
  createRoomWebSocket,
  startWebSocketHeartbeat,
  type WebSocketMessage,
} from "../services/websocket";
import type { Room } from "../types/room";
import { useAudioRecorder } from "../hooks/useAudioRecorder";
import {
  uploadRecording,
} from "../services/recordings";
import MeetingTranscript from "../components/MeetingTranscript";


function RoomPage() {
  const { roomCode } = useParams();
  const navigate = useNavigate();
  const [room, setRoom] = useState<Room | null>(null);
  const pollingIntervalRef = useRef<number | null>(null);
  const transcriptPollingIntervalRef = useRef<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);
  const stopHeartbeatRef = useRef<(() => void) | null>(null);
  const [llmActions, setLlmActions] = useState<Array<{id: string, label: string, description: string}>>([]);
  const [selectedAction, setSelectedAction] = useState<string>('');
  const [llmResult, setLlmResult] = useState<string | null>(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [transcriptSegments, setTranscriptSegments] = useState<TranscriptSegment[]>([]);
  const [transcriptLoading, setTranscriptLoading] = useState(true);
  const [llmCopySuccess, setLlmCopySuccess] = useState(false);
  const isHost =
    roomCode &&
    localStorage.getItem(
      `role:${roomCode}`
    ) === "host";

  const {
    initializeMicrophone,
    startRecording,
    stopRecording,
    releaseMicrophone,
    microphoneReady,
    isRecording,
    error: microphoneError,
  } = useAudioRecorder();

  const loadTranscript = useCallback(async (code: string) => {
    try {
      const response = await getMeetingTranscript(code);
      const sorted = [...response.segments].sort((a, b) => a.meeting_start - b.meeting_start);
      setTranscriptSegments(sorted);
    } catch (error) {
      console.error('Failed to load transcript:', error);
    } finally {
      setTranscriptLoading(false);
    }
  }, []);


  // ✅ New polling effect
  useEffect(() => {
    const shouldPoll =
      room?.status === "ended" &&
      transcriptSegments.length === 0 &&
      !transcriptLoading;

    if (shouldPoll) {
      if (transcriptPollingIntervalRef.current) {
        clearInterval(transcriptPollingIntervalRef.current);
        transcriptPollingIntervalRef.current = null;
      }
      transcriptPollingIntervalRef.current = window.setInterval(() => {
        if (roomCode) {
          loadTranscript(roomCode);
        }
      }, 3000);
    } else {
      if (transcriptPollingIntervalRef.current) {
        clearInterval(transcriptPollingIntervalRef.current);
        transcriptPollingIntervalRef.current = null;
      }
    }

    return () => {
      if (transcriptPollingIntervalRef.current) {
        clearInterval(transcriptPollingIntervalRef.current);
        transcriptPollingIntervalRef.current = null;
      }
    };
  }, [room?.status, transcriptSegments.length, transcriptLoading, roomCode, loadTranscript]);

  // Polling function to refresh room data
  const refreshRoom = useCallback(async () => {
    if (!roomCode) return;
    try {
      const data = await getRoom(roomCode);
      setRoom(data);
    } catch (error) {
      console.error("Failed to refresh room:", error);
    }
  }, [roomCode]);

  // Fetch available LLM actions
  useEffect(() => {
    const fetchActions = async () => {
      try {
        const res = await fetch('/api/llm/actions');
        const data = await res.json();
        setLlmActions(data.actions || []);
      } catch (error) {
        console.error('Failed to fetch LLM actions:', error);
      }
    };
    fetchActions();
  }, []);

  // Handle LLM generation
  const handleGenerateLLM = async () => {
    if (!selectedAction) return;
    
    setLlmLoading(true);
    setLlmError(null);
    setLlmResult(null);
    
    try {
      const res = await fetch(`/api/llm/${roomCode}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: selectedAction }),
      });
      
      const data = await res.json();
      
      if (data.success) {
        setLlmResult(data.result);
      } else {
        setLlmError(data.error || 'Failed to generate LLM response');
      }
    } catch (error) {
      setLlmError('An error occurred while generating the response.');
    } finally {
      setLlmLoading(false);
    }
  };

  const handleCopyLLM = async () => {
    if (!llmResult) return;
    try {
      await navigator.clipboard.writeText(llmResult);
      setLlmCopySuccess(true);
      setTimeout(() => setLlmCopySuccess(false), 3000);
    } catch {
      // Fallback
      const textarea = document.createElement('textarea');
      textarea.value = llmResult;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
      setLlmCopySuccess(true);
      setTimeout(() => setLlmCopySuccess(false), 3000);
    }
  };


  // Poll for room updates after meeting ends or during combining
  useEffect(() => {
    const shouldPoll =
      room?.status === "ended" &&
      room?.combined_audio_status !== "completed" &&
      room?.combined_audio_status !== "failed";

    if (shouldPoll) {
      // Clear any existing interval first
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
      pollingIntervalRef.current = window.setInterval(refreshRoom, 3000);
    } else {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
    }

    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
    };
  }, [room?.status, room?.combined_audio_status, refreshRoom]);

  useEffect(() => {
    if (!roomCode) {
      navigate("/");
      return;
    }

    const participantId =
      localStorage.getItem(
        `participant:${roomCode}`
      );

    if (!participantId) {
      navigate("/");
      return;
    }
    

   async function handleWebSocketMessage(
      message: WebSocketMessage
    ) {
        if (message.type === "error") {
        console.error(
          "WebSocket error:",
          message
        );

        return;
      }
      if (message.type !== "pong") {
        console.log(
          "WebSocket message:",
          message
        );
      }


      if (
        message.type ===
        "meeting_started"
      ) {
        setRoom((current) =>
          current
            ? {
                ...current,
                status: "recording",
              }
            : current
        );
        const startAt =
        message.recording_start_at ??
        Date.now();

      const delay =
        Math.max(
          0,
          startAt - Date.now()
        );

      window.setTimeout(
        () => {
          startRecording();
        },
        delay
      );
      }


      if (message.type === "meeting_ended") {
        setRoom((current) =>
          current
            ? {
                ...current,
                status: "ended",
              }
            : current
        );
        
        const recording = await stopRecording();

        if (recording) {
          console.log("Recording blob received, size:", recording.blob.size); // Optional log

          // ✅ Send empty segments array so backend runs VAD automatically
          await uploadRecording(
            roomCode!,
            participantId,
            recording.blob,
            [], // 👈 Empty array
            recording.startedAt,
            recording.endedAt
          );
        }

        releaseMicrophone();
        loadTranscript(roomCode!);
      }


      if (
        message.type ===
        "participant_connected"
      ) {
        refreshRoom();
      }


      if (
        message.type ===
        "participant_disconnected"
      ) {
        refreshRoom();
      }
    }
  
    async function initializeRoom() {
      try {
        const data = await getRoom(
          roomCode
        );

        setRoom(data);
        
        await initializeMicrophone();

        if (data.status === "recording" && !isRecording) {
          startRecording();
        }

        if (data.status === "ended") {
          // If we are still recording (meaning we missed the end message), stop and upload
          if (isRecording) {
            const recording = await stopRecording();
            if (recording) {
              await uploadRecording(
                roomCode,
                participantId,
                recording.blob,
                [],
                recording.startedAt,
                recording.endedAt
              );
            }
            releaseMicrophone();
          }
          loadTranscript(roomCode);
        }

        const socket =
          createRoomWebSocket(
            roomCode,
            participantId,
            handleWebSocketMessage,
            () => {
              setConnected(true);
            },
            () => {
              setConnected(false);
            }
          );

        socketRef.current = socket;

        stopHeartbeatRef.current =
          startWebSocketHeartbeat(socket);

      } catch (error) {
        setError(
          error instanceof Error
            ? error.message
            : "Failed to load room"
        );
      } finally {
        setLoading(false);
      }
    }


    initializeRoom();


    return () => {
      // Stop heartbeat
      stopHeartbeatRef.current?.();
      stopHeartbeatRef.current = null;

      // Close WebSocket
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, [roomCode, navigate, refreshRoom]);


  function startMeeting() {
    if (
      !socketRef.current ||
      socketRef.current.readyState !==
        WebSocket.OPEN
    ) {
      return;
    }

    socketRef.current.send(
      JSON.stringify({
        type: "start_meeting",
        timestamp: Date.now(),
      })
    );
  }


  function endMeeting() {
    if (
      !socketRef.current ||
      socketRef.current.readyState !==
        WebSocket.OPEN
    ) {
      return;
    }

    socketRef.current.send(
      JSON.stringify({
        type: "end_meeting",
        timestamp: Date.now(),
      })
    );
  }


  if (loading) {
    return (
      <main className="page">
        <p>Loading meeting...</p>
      </main>
    );
  }


  if (error || !room) {
    return (
      <main className="page">
        <div className="card">
          <h1>
            Something went wrong
          </h1>

          <p className="error">
            {error ||
              "Room not found"}
          </p>
        </div>
      </main>
    );
  }


  return (
    <main className="page">
      <section className="room">

        <div className="room-header">
          <div>
            <p>
              Meeting Room
            </p>

            <h1>
              {room.room_code}
            </h1>
          </div>

          {isHost && (
            <span className="host-badge">
              Host
            </span>
          )}
        </div>


        <div className="share">
          <p>
            Share this code with
            the other participants:
          </p>

          <strong>
            {room.room_code}
          </strong>
        </div>


        <div>
          WebSocket:{" "}
          {connected
            ? "Connected"
            : "Disconnected"}
        </div>


        <ParticipantList
          participants={
            room.participants
          }
        />


        <div className="meeting-status">
          <span
            className={`status ${room.status}`}
          >
            {room.status}
          </span>
        </div>


        {isHost &&
          room.status ===
            "waiting" && (
            <button
              className="button primary"
              onClick={
                startMeeting
              }
              disabled={
                !connected
              }
            >
              Start Meeting
            </button>
          )}

          
        <div className="microphone-status">
          <span className={`status-dot ${microphoneReady ? 'ready' : 'not-ready'}`} />
          Microphone: {microphoneReady ? 'Ready' : 'Not available'}
        </div>

        {isRecording && (
          <div className="recording-indicator">
            <span className="dot" />
            Recording in progress…
          </div>
        )}

        {microphoneError && <p className="error">{microphoneError}</p>}

        {isHost &&
          room.status ===
            "recording" && (
            <button
              className="button primary"
              onClick={
                endMeeting
              }
            >
              End Meeting
            </button>
          )}


        {!isHost &&
          room.status ===
            "waiting" && (
            <p>
              Waiting for the host
              to start the meeting...
            </p>
          )}


        {room.status ===
          "recording" && (
          <p>
            Meeting is currently
            recording.
          </p>
        )}


        {room.status ===
          "ended" && (
          <p>
            Meeting has ended.
          </p>
        )}

        {isHost && room.status === "ended" && (
          <div className="combined-audio-section">
            {(() => {
              // =============================================
              // 1. Determine which participants have recordings
              // =============================================
              const participantsWithRecordings = room.participants.filter(
                (p) => p.recording_status !== null && p.recording_status !== undefined
              );

              const total = participantsWithRecordings.length;
              const done = participantsWithRecordings.filter(
                (p) => p.recording_status === "transcribed"
              ).length;
              const allRecordingsTranscribed = total > 0 && done === total;

              // =============================================
              // 2. Combined audio status
              // =============================================
              const isCombining = room.combined_audio_status === "processing";
              const isReady = room.combined_audio_status === "completed";
              const hasFailed = room.combined_audio_status === "failed";
              const isIdle = room.combined_audio_status === "none" || !room.combined_audio_status;

              // =============================================
              // 3. Determine what to show
              // =============================================

              // Case 1: Combined audio is ready – show download button
              if (isReady) {
                return (
                  <div>
                    <p className="text-success">✅ Combined recording ready!</p>
                    <a
                      href={`/api/rooms/${roomCode}/combined-audio/download`}
                      download={`combined_${roomCode}.wav`}
                      className="button primary"
                    >
                      📥 Download Full Meeting Audio
                    </a>
                  </div>
                );
              }

              // Case 2: Currently combining – show disabled button with spinner
              if (isCombining) {
                return (
                  <button className="button secondary" disabled>
                    <span className="spinner" /> Generating combined audio… Please wait.
                  </button>
                );
              }

              // Case 3: Failed – show retry button
              if (hasFailed) {
                return (
                  <button
                    className="button primary"
                    onClick={async () => {
                      // ✅ Retry: call the endpoint again
                      const res = await fetch(`/api/rooms/${roomCode}/combine-audio`, {
                        method: "POST",
                      });
                      if (res.ok) {
                        await refreshRoom();
                      } else {
                        alert("Failed to retry combining.");
                      }
                    }}
                  >
                    🔄 Retry Generating Combined Audio
                  </button>
                );
              }

              // Case 4: Not all recordings are transcribed yet – show disabled button with progress
              if (!allRecordingsTranscribed) {
                const progressText =
                  total === 0
                    ? "⏳ Waiting for recordings to upload…"
                    : `⏳ Waiting for transcriptions (${done}/${total})…`;
                return (
                  <button className="button secondary" disabled>
                    {progressText}
                  </button>
                );
              }

              // Case 5: All recordings transcribed, but combined audio not generated yet (idle)
              if (isIdle) {
                return (
                  <button
                    className="button primary"
                    onClick={async () => {
                      const res = await fetch(`/api/rooms/${roomCode}/combine-audio`, {
                        method: "POST",
                      });
                      if (res.ok) {
                        await refreshRoom();
                      } else {
                        alert("Failed to start combining.");
                      }
                    }}
                  >
                    🎵 Generate Combined Recording
                  </button>
                );
              }

              // Fallback: should never reach here
              return null;
            })()}
          </div>
        )}

        {/* ============================================
            LLM Features Section
            ============================================ */}
        {room.status === "ended" && (
          <div className="llm-section">
            <div className="llm-header">
              <h3>🤖 AI Meeting Intelligence</h3>
              <p className="llm-subtitle">
                Generate summaries, extract action items, and more using AI.
              </p>
            </div>

            {transcriptLoading ? (
              <div className="llm-loading">
                <span className="spinner"></span>
                <span>Loading transcript...</span>
              </div>
            ) : transcriptSegments.length > 0 ? (
              <>
                <div className="llm-controls">
                  <select
                    className="llm-select"
                    value={selectedAction}
                    onChange={(e) => {
                      setSelectedAction(e.target.value);
                      setLlmResult(null);
                      setLlmError(null);
                    }}
                    disabled={llmLoading}
                  >
                    <option value="">Select an action...</option>
                    {llmActions.map((action) => (
                      <option key={action.id} value={action.id}>
                        {action.label}
                      </option>
                    ))}
                  </select>

                  <button
                    className="button primary"
                    onClick={handleGenerateLLM}
                    disabled={!selectedAction || llmLoading}
                  >
                    {llmLoading ? '⏳ Generating...' : '🚀 Generate'}
                  </button>
                </div>

                {llmError && <div className="llm-error">{llmError}</div>}

                {llmLoading && (
                  <div className="llm-loading">
                    <span className="spinner"></span>
                    <span>Generating AI response... This may take a few seconds.</span>
                  </div>
                )}

                {llmResult && (
                  <div className="llm-result">
                    <div className="llm-result-header">
                      <span className="llm-result-icon">✨</span>
                      <span className="llm-result-title">
                        {llmActions.find(a => a.id === selectedAction)?.label || 'AI Response'}
                      </span>
                      <button
                        className="llm-copy-btn"
                        onClick={handleCopyLLM}
                        title="Copy to clipboard"
                      >
                        {llmCopySuccess ? '✅ Copied!' : '📋 Copy'}
                      </button>
                    </div>
                    <div className="llm-result-content">
                      {llmResult.split('\n').map((line, i) => (
                        <React.Fragment key={i}>
                          {line}
                          <br />
                        </React.Fragment>
                      ))}
                    </div>
                  </div>
                )}
              </>
            ) : (
              <p className="empty-text">No transcript available yet.</p>
            )}
          </div>
        )}

        <MeetingTranscript
          roomCode={roomCode}
          meetingEnded={room.status === "ended"}
        />

      </section>
    </main>
  );
}


export default RoomPage;