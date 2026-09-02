import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createRoom } from "../services/api";

function CreateRoomPage() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleCreateRoom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); // prevents page refresh
    const trimmedName = name.trim();
    if (!trimmedName) {
      setError("Please enter your name");
      return;
    }
    try {
      setLoading(true);
      setError("");
      const room = await createRoom(trimmedName);
      localStorage.setItem(`participant:${room.room_code}`, room.participant_id);
      localStorage.setItem(`role:${room.room_code}`, "host");
      navigate(`/room/${room.room_code}`);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Failed to create room");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <section className="card">
        <h1>Create a Meeting</h1>
        <p>
          Create a room and share the room code with the other participants.
        </p>

        <form onSubmit={handleCreateRoom}>
          <label htmlFor="name">Your name</label>
          <input
            id="name"
            type="text"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Ahmed or Sarah"
            disabled={loading}
          />

          {error && <p className="error">{error}</p>}

          <button type="submit" className="button primary" disabled={loading}>
            {loading ? "⏳ Creating..." : "🚀 Create Room"}
          </button>
        </form>
      </section>
    </main>
  );
}

export default CreateRoomPage;