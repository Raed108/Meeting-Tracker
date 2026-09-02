from dataclasses import dataclass

import wave
import numpy as np

@dataclass
class SpeechInterval:
    start_time: float
    end_time: float


MIN_SPEECH_DURATION = 0.30
MERGE_GAP = 1.0
MAX_CHUNK_DURATION = 50.0
PADDING = 0.20


# vad.py - Add this new function


def detect_speech_energy(
    audio_path: str,
    sample_rate: int = 16000,
    frame_duration_ms: int = 30,
    energy_threshold: float = 0.02,  # Same as your frontend VAD_THRESHOLD
    min_speech_duration_ms: int = 300,
    min_silence_duration_ms: int = 700,
) -> list[SpeechInterval]:
    """
    Reads a WAV file and returns speech intervals using energy-based VAD.
    This perfectly replicates your frontend VAD logic but runs on the server.
    """
    # Read the WAV file
    with wave.open(audio_path, 'rb') as wf:
        params = wf.getparams()
        n_channels, sampwidth, framerate, n_frames = params[:4]
        
        # Read raw data
        raw_data = wf.readframes(n_frames)
        # Convert to numpy array (int16)
        audio_data = np.frombuffer(raw_data, dtype=np.int16)
        
        # Convert to float normalized between -1 and 1
        audio_data = audio_data.astype(np.float32) / 32768.0
        
        # If stereo, convert to mono by averaging channels
        if n_channels == 2:
            audio_data = audio_data.reshape(-1, 2).mean(axis=1)
        
        # Resample if necessary (optional, but keeps consistent)
        # For simplicity, we assume the audio is already 16kHz from your normalize_audio step.
        
    # Calculate frame size in samples
    frame_size = int(framerate * (frame_duration_ms / 1000.0))
    step_size = frame_size
    
    speech_flags = []
    timestamps = []
    
    # Slide through the audio
    for start in range(0, len(audio_data) - frame_size, step_size):
        frame = audio_data[start:start + frame_size]
        # Calculate RMS (Root Mean Square) energy
        rms = np.sqrt(np.mean(frame ** 2))
        
        timestamp = start / framerate
        is_speech = rms > energy_threshold
        
        speech_flags.append(is_speech)
        timestamps.append(timestamp)
    
    # Convert flags to intervals (replicates your frontend logic)
    segments = []
    in_speech = False
    speech_start = 0.0
    
    min_speech_frames = int(min_speech_duration_ms / frame_duration_ms)
    min_silence_frames = int(min_silence_duration_ms / frame_duration_ms)
    
    silence_counter = 0
    speech_counter = 0
    
    for i, is_speech in enumerate(speech_flags):
        current_time = timestamps[i]
        
        if is_speech:
            silence_counter = 0
            speech_counter += 1
            if not in_speech and speech_counter >= min_speech_frames:
                # Speech started (with debounce)
                in_speech = True
                speech_start = current_time
        else:
            speech_counter = 0
            silence_counter += 1
            if in_speech and silence_counter >= min_silence_frames:
                # Speech ended (with debounce)
                in_speech = False
                segments.append(SpeechInterval(
                    start_time=speech_start,
                    end_time=current_time
                ))
    
    # If still speaking at the end of audio
    if in_speech:
        segments.append(SpeechInterval(
            start_time=speech_start,
            end_time=audio_data.shape[0] / framerate
        ))
    
    return segments


def post_process_segments(
    segments: list[SpeechInterval],
    audio_duration: float,
) -> list[SpeechInterval]:

    # ----------------------------------------
    # 1. Remove very short segments
    # ----------------------------------------

    filtered = [
        segment
        for segment in segments
        if (
            segment.end_time
            - segment.start_time
        ) >= MIN_SPEECH_DURATION
    ]

    if not filtered:
        return []

    # ----------------------------------------
    # 2. Merge nearby segments
    # ----------------------------------------

    merged: list[SpeechInterval] = []

    current = filtered[0]

    for next_segment in filtered[1:]:

        gap = (
            next_segment.start_time
            - current.end_time
        )

        if gap <= MERGE_GAP:
            current = SpeechInterval(
                start_time=current.start_time,
                end_time=max(
                    current.end_time,
                    next_segment.end_time,
                ),
            )
        else:
            merged.append(current)
            current = next_segment

    merged.append(current)

    # ----------------------------------------
    # 3. Split long segments
    # ----------------------------------------

    final_segments: list[SpeechInterval] = []

    for segment in merged:

        start = segment.start_time
        end = segment.end_time

        while (
            end - start
            > MAX_CHUNK_DURATION
        ):
            chunk_end = (
                start
                + MAX_CHUNK_DURATION
            )

            final_segments.append(
                SpeechInterval(
                    start_time=start,
                    end_time=chunk_end,
                )
            )

            start = chunk_end

        final_segments.append(
            SpeechInterval(
                start_time=start,
                end_time=end,
            )
        )

    # ----------------------------------------
    # 4. Add padding without creating overlap
    # ----------------------------------------

    padded: list[SpeechInterval] = []

    for index, segment in enumerate(final_segments):

        start = max(
            0,
            segment.start_time - PADDING,
        )

        end = min(
            audio_duration,
            segment.end_time + PADDING,
        )

        # Prevent overlap with previous chunk
        if padded:
            start = max(
                start,
                padded[-1].end_time,
            )

        padded.append(
            SpeechInterval(
                start_time=start,
                end_time=end,
            )
        )

    return padded