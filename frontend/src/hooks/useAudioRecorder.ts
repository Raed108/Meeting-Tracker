import { useCallback, useRef, useState } from "react";

// Updated: No longer includes segments
interface RecordingResult {
  blob: Blob;
  startedAt: number;
  endedAt: number;
}

export function useAudioRecorder() {
  // ------------------------------------------
  // Media stream
  // ------------------------------------------
  const streamRef = useRef<MediaStream | null>(null);

  // ------------------------------------------
  // Media recorder
  // ------------------------------------------
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  // ------------------------------------------
  // Recording timestamps
  // ------------------------------------------
  const startedAtRef = useRef<number | null>(null);

  // ------------------------------------------
  // React state
  // ------------------------------------------
  const [microphoneReady, setMicrophoneReady] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ------------------------------------------
  // Request microphone permission
  // ------------------------------------------
  const initializeMicrophone = useCallback(async () => {
    try {
      setError(null);

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      // Monitor microphone track state
      const audioTrack = stream.getAudioTracks()[0];
      if (audioTrack) {
        console.log("Microphone track started:", audioTrack.label);
        audioTrack.onended = () => console.warn("Microphone track ended unexpectedly");
        audioTrack.onmute = () => console.warn("Microphone track muted");
        audioTrack.onunmute = () => console.log("Microphone track unmuted");
      }

      streamRef.current = stream;
      setMicrophoneReady(true);
      return true;
    } catch (err) {
      console.error("Microphone permission failed:", err);
      setError("Microphone permission is required.");
      setMicrophoneReady(false);
      return false;
    }
  }, []);

  // ------------------------------------------
  // Start recording
  // ------------------------------------------
  const startRecording = useCallback(() => {
    const stream = streamRef.current;

    if (!stream) {
      setError("Microphone is not initialized.");
      return;
    }

    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      return;
    }

    // Reset chunks
    chunksRef.current = [];

    // Determine supported MIME type
    let mimeType = "";
    if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) {
      mimeType = "audio/webm;codecs=opus";
    } else if (MediaRecorder.isTypeSupported("audio/webm")) {
      mimeType = "audio/webm";
    }

    const recorder = mimeType
      ? new MediaRecorder(stream, { mimeType })
      : new MediaRecorder(stream);

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        chunksRef.current.push(event.data);
      }
    };

    recorder.onstart = () => {
      startedAtRef.current = Date.now();
      setIsRecording(true);
    };

    recorder.onerror = (event) => {
      console.error("Recorder error:", event);
      setError("An error occurred while recording.");
      setIsRecording(false);
    };

    recorderRef.current = recorder;
    recorder.start(1000); // Emit data every second
  }, []);

  // ------------------------------------------
  // Stop recording
  // ------------------------------------------
  const stopRecording = useCallback((): Promise<RecordingResult | null> => {
    return new Promise((resolve) => {
      const recorder = recorderRef.current;

      if (!recorder || recorder.state === "inactive") {
        resolve(null);
        return;
      }

      recorder.onstop = () => {
        const endedAt = Date.now();
        const startedAt = startedAtRef.current ?? endedAt;

        // Build the final audio blob
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });

        // Cleanup
        setIsRecording(false);
        recorderRef.current = null;
        chunksRef.current = [];
        startedAtRef.current = null;

        // Return result WITHOUT segments (backend will handle VAD)
        resolve({
          blob,
          startedAt,
          endedAt,
        });
      };

      recorder.stop();
    });
  }, []);

  // ------------------------------------------
  // Release microphone
  // ------------------------------------------
  const releaseMicrophone = useCallback(() => {
    const stream = streamRef.current;

    if (stream) {
      stream.getTracks().forEach((track) => {
        track.stop();
      });
    }

    streamRef.current = null;
    setMicrophoneReady(false);
  }, []);

  // ------------------------------------------
  // Return
  // ------------------------------------------
  return {
    initializeMicrophone,
    startRecording,
    stopRecording,
    releaseMicrophone,
    microphoneReady,
    isRecording,
    error,
  };
}