import {
  ArrowUpRight,
  Bookmark,
  CalendarDays,
  Clock3,
  MapPin,
} from "lucide-react";
import { format } from "date-fns";

function displayDate(value) {
  if (!value) return "Date not announced";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date not announced" : format(date, "MMM d, yyyy");
}

function EventCard({ event, onToggleSave }) {
  return (
    <article className="event-card">
      <div className="event-card-main">
        <div className="event-card-topline">
          <span className="source-pill">{event.source_name}</span>
          <span className={`event-format ${event.event_format.toLowerCase().replace(" ", "-")}`}>
            {event.event_format}
          </span>
          {event.source_verified && <span className="verified-label">Live verified</span>}
          <span className={`status-pill status-${(event.registration_status || "unverified").toLowerCase()}`}>{event.registration_status || "UNVERIFIED"}</span>
          <span className={`eligibility-pill eligibility-${(event.eligibility_label || "unclear").toLowerCase().replaceAll(" ", "-")}`}>{event.eligibility_label || "UNCLEAR"}</span>
        </div>
        <a className="event-title" href={event.url} target="_blank" rel="noreferrer">
          {event.title}
          <ArrowUpRight size={16} aria-hidden="true" />
        </a>
        <p className="event-description">{event.description || "Open the organizer page for details."}</p>
        <div className="event-meta">
          <span><CalendarDays size={15} />{displayDate(event.start_at)}</span>
          {event.registration_deadline && (
            <span><Clock3 size={15} />Register by {displayDate(event.registration_deadline)}</span>
          )}
          {event.location && <span><MapPin size={15} />{event.location}</span>}
        </div>
        {event.tags?.length > 0 && (
          <div className="event-tags">
            {event.tags.map((tag) => <span key={tag}>{tag}</span>)}
          </div>
        )}
        {event.organizer && <p className="event-eligibility"><strong>Organiser:</strong> {event.organizer}</p>}
        {event.eligibility && <p className="event-eligibility"><strong>Eligibility:</strong> {event.eligibility}</p>}
        {event.eligibility_reason && <p className="event-eligibility"><strong>Why:</strong> {event.eligibility_reason}</p>}
        <p className="event-eligibility"><strong>Verification:</strong> {event.verification_reason || event.verification_status || "UNVERIFIED"}</p>
        {(event.prize_pool || event.team_size || event.registration_fee) && (
          <div className="event-tags">
            {event.prize_pool && <span>Prize: {event.prize_pool}</span>}
            {event.team_size && <span>Team: {event.team_size}</span>}
            {event.registration_fee && <span>Fee: {event.registration_fee}</span>}
          </div>
        )}
        {event.registration_url && (
          <a className="registration-link" href={event.registration_url} target="_blank" rel="noreferrer">Registration page <ArrowUpRight size={13} /></a>
        )}
        {event.sources?.length > 1 && (
          <div className="source-provenance"><strong>Also found on:</strong> {event.sources.filter((source) => source.source_id !== event.source_id).map((source) => <a key={`${source.source_id}-${source.url}`} href={source.url} target="_blank" rel="noreferrer">{source.source_id}</a>)}</div>
        )}
        <small className="retrieved-time">Retrieved {displayDate(event.retrieved_at)}</small>
      </div>
      <aside className="event-card-side">
        <div className="match-score">
          <strong>{event.relevance_score}</strong>
          <span>match</span>
        </div>
        <p>{event.match_reason}</p>
        <button
          className={`save-event-button ${event.is_saved ? "is-saved" : ""}`}
          type="button"
          onClick={() => onToggleSave(event)}
          aria-label={event.is_saved ? "Remove saved event" : "Save event"}
        >
          <Bookmark size={16} fill={event.is_saved ? "currentColor" : "none"} />
          {event.is_saved ? "Saved" : "Save"}
        </button>
      </aside>
    </article>
  );
}

export default EventCard;
