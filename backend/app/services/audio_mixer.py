import os
import subprocess  # ✅ FIXED: added the missing import
from pathlib import Path
from sqlalchemy.orm import Session
from ..models import Room, Recording

UPLOAD_DIR = Path("uploads")

def combine_meeting_recordings(room_id: str, db: Session):
    """
    Mixes all participant recordings into a single audio file,
    aligned by their actual start times relative to the meeting start.
    """
    # 1. Fetch the room
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        print(f"❌ Room {room_id} not found")
        return

    # 2. Get all successfully transcribed recordings (they have normalized_path)
    recordings = (
        db.query(Recording)
        .filter(Recording.room_id == room_id)
        .filter(Recording.status == "transcribed")
        .filter(Recording.normalized_path.isnot(None))
        .order_by(Recording.started_at)
        .all()
    )

    if not recordings:
        print(f"❌ No completed recordings found for room {room_id}")
        room.combined_audio_status = "failed"
        db.commit()
        return

    if room.recording_start_at is not None:
        meeting_start = room.recording_start_at
        print(f"🎯 Using room.recording_start_at: {meeting_start}")
    else:
        # Fallback to earliest recording start (backward compatibility)
        meeting_start = min(r.started_at for r in recordings)
        print(f"⚠️ Using fallback min(started_at): {meeting_start}")

    # If only one person, just copy that file
    if len(recordings) == 1:
        src = Path(recordings[0].normalized_path)
        room_dir = UPLOAD_DIR / room.room_code
        room_dir.mkdir(parents=True, exist_ok=True)
        dest = room_dir / f"combined_{room.room_code}.wav"
        
        import shutil
        shutil.copy(src, dest)
        
        room.combined_audio_path = str(dest)
        room.combined_audio_status = "completed"
        db.commit()
        print(f"✅ Single recording copied for room {room.room_code}")
        return

    # 3. Find the absolute meeting start time (earliest recording start)
    meeting_start = min(r.started_at for r in recordings)

    # 4. Prepare the ffmpeg command
    cmd = ["ffmpeg"]
    
    # Add all input files
    input_paths = []
    for rec in recordings:
        path = str(Path(rec.normalized_path))
        input_paths.append(path)
        cmd.extend(["-i", path])

    # Build the filter graph
    # Example: [0:a]adelay=1000|1000[a0];[1:a]adelay=2000|2000[a1];[a0][a1]amix=inputs=2:duration=longest:dropout_transition=2,volume=1.5[out]
    filter_parts = []
    print(f"🕒 Meeting reference: {meeting_start}")
    for i, rec in enumerate(recordings):
        # Calculate offset from meeting start (in milliseconds)
        offset_ms = int((rec.started_at - meeting_start))
        print(f"   {rec.participant.name} started at {rec.started_at}, offset: {offset_ms}ms")
        # offset_ms should be >= 0
        if offset_ms < 0:
            print(f"⚠️ Negative offset for recording {rec.id}: {offset_ms}ms, clamping to 0")
            offset_ms = 0
        filter_parts.append(f"[{i}:a]adelay={offset_ms}|{offset_ms}[a{i}]")
    
    # Amix all streams together
    inputs = "".join([f"[a{i}]" for i in range(len(recordings))])
    filter_parts.append(f"{inputs}amix=inputs={len(recordings)}:duration=longest:dropout_transition=2,volume=1.5[out]")
    
    filter_complex = ";".join(filter_parts)
    cmd.extend(["-filter_complex", filter_complex])
    cmd.extend(["-map", "[out]"])

    # Output path
    room_dir = UPLOAD_DIR / room.room_code
    room_dir.mkdir(parents=True, exist_ok=True)
    output_path = room_dir / f"combined_{room.room_code}.wav"
    cmd.append(str(output_path))

    # Overwrite if exists
    cmd.append("-y")

    # print(f"🎵 Running ffmpeg command for room {room.room_code}")
    # print(f"🎵 ffmpeg command: {' '.join(cmd)}")

    

    # 5. Execute the command
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True
        )
        # print(f"✅ ffmpeg stdout: {result.stdout}")
        # print(f"✅ ffmpeg stderr: {result.stderr}")
        
        # Verify the file was created
        if output_path.exists() and output_path.stat().st_size > 0:
            room.combined_audio_path = str(output_path)
            room.combined_audio_status = "completed"
            db.commit()
            print(f"✅ Combined audio created for room {room.room_code} at {output_path}")
        else:
            raise Exception("Output file is empty or not created")

    except subprocess.CalledProcessError as e:
        print(f"❌ ffmpeg failed with error: {e.stderr}")
        room.combined_audio_status = "failed"
        db.commit()
        
    except Exception as e:
        print(f"❌ Failed to combine audio: {e}")
        room.combined_audio_status = "failed"
        db.commit()