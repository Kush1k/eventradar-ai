import { useEffect, useMemo, useState } from "react";
import { ArrowDownToLine, CalendarDays, LoaderCircle } from "lucide-react";
import EventCard from "../components/EventCard";
import { downloadEvents, fetchEvents, getApiError, setEventSaved } from "../services/api";

function Calendar() {
  const [events, setEvents] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    let active = true;
    fetchEvents()
      .then((result) => { if (active) setEvents(result); })
      .catch((requestError) => { if (active) setError(getApiError(requestError)); })
      .finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, []);

  const orderedEvents = useMemo(() => [...events].sort((a, b) => {
    if (!a.start_at) return 1;
    if (!b.start_at) return -1;
    return new Date(a.start_at) - new Date(b.start_at);
  }), [events]);

  async function handleSave(event) {
    try {
      const updated = await setEventSaved(event.id, !event.is_saved);
      setEvents((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (requestError) {
      setError(getApiError(requestError));
    }
  }

  async function handleExport() {
    setError("");
    setExporting(true);
    try {
      await downloadEvents("ics");
    } catch (requestError) {
      setError(getApiError(requestError));
    } finally {
      setExporting(false);
    }
  }

  return (
    <section className="content page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow"><CalendarDays size={15} /> YOUR EVENT TIMELINE</p>
          <h1>Event calendar</h1>
          <p className="subtitle">Keep upcoming hackathon dates and registration deadlines in one place.</p>
        </div>
        <button className="secondary-button" type="button" onClick={handleExport} disabled={exporting}>
          {exporting ? <LoaderCircle className="spin" size={16} /> : <ArrowDownToLine size={16} />} Export .ics
        </button>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      <div className="calendar-summary">
        <div><strong>{orderedEvents.length}</strong><span>Upcoming events</span></div>
        <div><strong>{orderedEvents.filter((event) => event.registration_deadline).length}</strong><span>With registration deadlines</span></div>
      </div>
      {isLoading ? (
        <div className="loading-state"><LoaderCircle className="spin" size={22} /> Loading your timeline…</div>
      ) : orderedEvents.length ? (
        <div className="event-list">
          {orderedEvents.map((event) => <EventCard key={event.id} event={event} onToggleSave={handleSave} />)}
        </div>
      ) : (
        <div className="empty-state page-empty">
          <div className="empty-icon"><CalendarDays size={28} /></div>
          <h3>No events on your calendar</h3>
          <p>Run a live discovery session and verified event dates will appear here.</p>
        </div>
      )}
    </section>
  );
}

export default Calendar;