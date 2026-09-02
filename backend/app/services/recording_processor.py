from pathlib import Path
import re


from ..database import SessionLocal
from ..models import (
    Participant,
    Recording,
    Transcript,
    SpeechSegment,
    TranscriptSegment,
)

from .audio import (
    get_audio_duration,
    normalize_audio,
    extract_audio_segment,
)

from .transcription import (
    transcribe_audio,
)

from .vad import (
    SpeechInterval,
    post_process_segments,
)


MIN_TRANSCRIPTION_DURATION = 1.0


def is_invalid_transcript(text: str) -> bool:
    return not text.strip()

def clean_transcription(text: str) -> str:
    if not text:
        return ""

    # Remove any whitespace-delimited word/token containing @@@
    text = re.sub(r"\S*@@@\S*", " ", text)

    # Remove repeated whitespace
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def process_recording(
    recording_id: str,
):
    db = SessionLocal()
    recording = None
    participant = None

    try:
        # ------------------------------------
        # Find recording
        # ------------------------------------

        recording = (
            db.query(Recording)
            .filter(
                Recording.id == recording_id
            )
            .first()
        )

        if recording is None:
            return

        participant = db.query(Participant).filter(Participant.id == recording.participant_id).first()

        # ------------------------------------
        # Audio processing
        # ------------------------------------

        recording.status = "processing"
        if participant:
            participant.recording_status = "processing"
        db.commit()

        input_path = Path(
            recording.original_path
        )

        output_path = (
            input_path.parent
            / f"{recording.id}.wav"
        )

        normalize_audio(
            str(input_path),
            str(output_path),
        )

        duration = get_audio_duration(
            str(output_path)
        )

        recording.normalized_path = str(
            output_path
        )

        recording.duration_seconds = duration

        db.commit()

        # ------------------------------------
        # Get raw speech segments (Frontend)
        # ------------------------------------

        speech_segments = (
            db.query(SpeechSegment)
            .filter(
                SpeechSegment.recording_id
                == recording.id
            )
            .order_by(
                SpeechSegment.start_time
            )
            .all()
        )

        print(
            f"Found {len(speech_segments)} "
            f"frontend speech segments"
        )

        # ------------------------------------
        # Generate raw intervals
        # ------------------------------------

        if speech_segments:
            # If frontend sent them, use them (but you'll stop sending them)
            raw_intervals = [
                SpeechInterval(
                    start_time=segment.start_time,
                    end_time=segment.end_time,
                )
                for segment in speech_segments
            ]
        else:
            # NEW: Run VAD on the server using the audio file!
            print("No frontend segments found. Running server-side VAD...")
            from .vad import detect_speech_energy  # Import the new function
            
            raw_intervals = detect_speech_energy(
                str(output_path)  # Your normalized .wav file
            )
            print(f"Server VAD found {len(raw_intervals)} raw intervals")

        # ------------------------------------
        # VAD post-processing
        # ------------------------------------

        processed_intervals = (
            post_process_segments(
                raw_intervals,
                duration,
            )
        )

        print(
            f"After VAD post-processing: "
            f"{len(processed_intervals)} "
            f"transcription chunks"
        )

        for index, interval in enumerate(
            processed_intervals
        ):
            print(
                f"Chunk {index + 1}: "
                f"{interval.start_time:.2f}s -> "
                f"{interval.end_time:.2f}s "
                f"({interval.end_time - interval.start_time:.2f}s)"
            )

        # ------------------------------------
        # Transcription
        # ------------------------------------

        recording.status = "transcribing"
        if participant:
            participant.recording_status = "transcribing"
        db.commit()

        transcript_texts = []

        for index, interval in enumerate(
            processed_intervals
        ):
            duration = (
                interval.end_time
                - interval.start_time
            )

            if duration < MIN_TRANSCRIPTION_DURATION:
                print(
                    f"Skipping short chunk: "
                    f"{interval.start_time:.2f}s -> "
                    f"{interval.end_time:.2f}s "
                    f"({duration:.2f}s)"
                )
                continue
            
            print(
                f"\nProcessing chunk "
                f"{index + 1}/"
                f"{len(processed_intervals)}"
            )

            print(
                f"Time: "
                f"{interval.start_time:.2f}s -> "
                f"{interval.end_time:.2f}s"
            )

            segment_path = (
                input_path.parent
                / (
                    f"{recording.id}_"
                    f"segment_{index}.wav"
                )
            )

            # --------------------------------
            # Extract audio
            # --------------------------------

            extract_audio_segment(
                str(output_path),
                str(segment_path),
                interval.start_time,
                interval.end_time,
            )

            # --------------------------------
            # Transcribe
            # --------------------------------

            text = transcribe_audio(
                str(segment_path)
            )

            text = clean_transcription(text)

            if is_invalid_transcript(text):
                print(
                    f"Skipping invalid transcription: {text!r}"
                )
                continue

            print(
                f"Transcript: {text}"
            )
            # --------------------------------
            # Save transcript segment
            # --------------------------------

            transcript_segment = (
                TranscriptSegment(
                    recording_id=recording.id,
                    participant_id=(
                        recording.participant_id
                    ),
                    start_time=(
                        interval.start_time
                    ),
                    end_time=(
                        interval.end_time
                    ),
                    text=text,
                )
            )

            db.add(
                transcript_segment
            )

            transcript_texts.append(text)

        # ------------------------------------
        # Make sure segments are persisted
        # ------------------------------------

        db.flush()

        # ------------------------------------
        # Save complete transcript
        # ------------------------------------

        transcript_segments = (
            db.query(TranscriptSegment)
            .filter(
                TranscriptSegment.recording_id == recording.id
            )
            .order_by(
                TranscriptSegment.start_time
            )
            .all()
        )

        full_text = " ".join(
            segment.text
            for segment in transcript_segments
        )

        transcript = Transcript(
            recording_id=recording.id,
            participant_id=(
                recording.participant_id
            ),
            text=full_text,
            status="completed",
        )

        db.add(transcript)

        recording.status = "transcribed"
        # participant = db.query(Participant).filter(Participant.id == recording.participant_id).first()
        if participant:
            participant.recording_status = "transcribed"
        db.commit()

        print(
            f"\nRecording {recording_id} "
            f"successfully transcribed."
        )

    except Exception as exc:

        db.rollback()

        print(
            f"Recording processing failed "
            f"for {recording_id}: {exc}"
        )

        if recording is not None:

            recording.status = "failed"
            recording.error_message = str(exc)
            participant = db.query(Participant).filter(Participant.id == recording.participant_id).first()
            if participant:
                participant.recording_status = "failed"
            db.commit()   # one commit with all changes

    finally:
        db.close()