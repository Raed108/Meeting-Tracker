import type { Participant } from "../types/room";

interface Props {
  participants: Participant[];
}

function ParticipantList({
  participants,
}: Props) {
  return (
    <div className="participants">
      <h2>Participants</h2>

      {participants.map((participant) => (
        <div
          key={participant.id}
          className="participant"
        >
          <span className="status-dot" />

          <span>
            {participant.name}
          </span>
        </div>
      ))}
    </div>
  );
}

export default ParticipantList;