import { Link } from "react-router-dom";

function HomePage() {
  return (
    <main className="page">
      <section className="hero">
        <div>
          <h1>🎙️ Meeting Tracker</h1>
          <p>
            Record and transcribe your meetings with speaker‑aware
            transcription. No sign‑up required.
          </p>
          <div className="actions">
            <Link to="/create" className="button primary">
              Create a Room
            </Link>
            <Link to="/join" className="button secondary">
              Join a Room
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}

export default HomePage;