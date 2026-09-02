import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { joinRoom } from "../services/api";

function JoinRoomPage() {
  const navigate = useNavigate();
  const [roomCode, setRoomCode] = useState("");
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedCode = roomCode.trim();
    const normalizedName = name.trim();

    if (!/^\d{6}$/.test(normalizedCode)) {
      setError("Room code must be 6 digits.");
      return;
    }
    if (!normalizedName) {
      setError("Please enter your name.");
      return;
    }

    try {
      setLoading(true);
      setError("");
      const participant = await joinRoom(normalizedCode, normalizedName);
      localStorage.setItem(`participant:${participant.room_code}`, participant.participant_id);
      localStorage.setItem(`role:${participant.room_code}`, "participant");
      navigate(`/room/${participant.room_code}`);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Failed to join room");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <section className="card">
        <h1>Join a Meeting</h1>
        <p>Enter your name and the 6‑digit room code to join.</p>

        <form onSubmit={handleSubmit}>
          <label htmlFor="name">Your name</label>
          <input
            id="name"
            type="text"
            placeholder="e.g. Ahmed or Sarah"
            value={name}
            onChange={(event) => setName(event.target.value)}
            disabled={loading}
          />

          <label htmlFor="roomCode">Room code</label>
          <input
            id="roomCode"
            type="text"
            placeholder="123456"
            maxLength={6}
            value={roomCode}
            onChange={(event) =>
              setRoomCode(event.target.value.replace(/\D/g, ""))
            }
            disabled={loading}
          />

          {error && <p className="error">{error}</p>}

          <button type="submit" className="button primary" disabled={loading}>
            {loading ? "⏳ Joining..." : "Join Room"}
          </button>
        </form>
      </section>
    </main>
  );
}

export default JoinRoomPage;