import time
import threading
from functools import lru_cache

from transformers import (
    AutoProcessor,
    CohereAsrForConditionalGeneration,
)
from transformers.audio_utils import load_audio


MODEL_NAME = (
    "CohereLabs/cohere-transcribe-arabic-07-2026"
)

_model_lock = threading.Lock()

@lru_cache(maxsize=1)
def get_transcription_model():
    print("Loading Cohere STT model...")

    processor = AutoProcessor.from_pretrained(
        MODEL_NAME
    )

    model = (
        CohereAsrForConditionalGeneration
        .from_pretrained(
            MODEL_NAME,
            device_map="auto",
        )
    )

    print(f"Model device: {model.device}")
    print("Cohere STT model loaded.")

    return processor, model


def transcribe_audio(
    audio_path: str,
) -> str:
    
    with _model_lock:
        processor, model = (
            get_transcription_model()
        )

        print("Loading audio...")

        audio = load_audio(
            audio_path,
            sampling_rate=16000,
        )

        duration = len(audio) / 16000

        print(
            f"Audio duration: "
            f"{duration / 60:.2f} minutes"
        )

        print("Processing audio...")

        start_time = time.time()

        inputs = processor(
            audio=audio,
            sampling_rate=16000,
            return_tensors="pt",
            language="ar",
        )

        inputs = inputs.to(
            model.device,
            dtype=model.dtype,
        )

        print("Starting transcription...")

        outputs = model.generate(
            **inputs,
            max_new_tokens=256,
        )

        elapsed = time.time() - start_time

        text = processor.batch_decode(
            outputs,
            skip_special_tokens=True,
        )[0].strip()

        rtf = (
            duration / elapsed
            if elapsed > 0
            else 0
        )

        print()
        print(
            "================ TRANSCRIPTION ================"
        )
        print(text)
        print()
        print(
            f"Audio duration: {duration:.2f}s"
        )
        print(
            f"Processing time: {elapsed:.2f}s"
        )
        print(
            f"RTFx: {rtf:.2f}"
        )
        print(
            "================================================"
        )

        return text