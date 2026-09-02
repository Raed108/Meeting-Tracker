from app.services.transcription import transcribe_audio


audio_path = "./uploads/703327/72fd2b36-4749-41e9-8b52-87c1378b6f4e.wav"

result = transcribe_audio(audio_path)

print("\n================ RESULT ================\n")
print(result)