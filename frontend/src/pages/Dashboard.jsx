import {
  CalendarDays,
  Trophy,
  Clock,
  Globe,
  Sparkles,
  Search,
  ArrowUpRight,
  Plus,
  ChevronRight
} from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import EventCard from "../components/EventCard";
import { fetchEvents, fetchProfile, getApiError, setEventSaved } from "../services/api";

function Dashboard() {
  const navigate = useNavigate();
  const [events, setEvents] = useState([]);
  const [profile, setProfile] = useState(null);
  const [closingSoon, setClosingSoon] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const profileId = Number(window.localStorage.getItem("eventradarProfileId")) || 1;
    Promise.all([fetchEvents({ limit: 100, profile_id: profileId }), fetchProfile(profileId)])
      .then(([foundEvents, studentProfile]) => {
        if (!active) return;
        setEvents(foundEvents);
        setProfile(studentProfile);
        const now = Date.now();
        setClosingSoon(foundEvents.filter((event) => {
          if (!event.registration_deadline) return false;
          const remaining = new Date(event.registration_deadline).getTime() - now;
          return remaining >= 0 && remaining <= 14 * 24 * 60 * 60 * 1000;
        }).length);
      })
      .catch((requestError) => {
        if (active) setError(getApiError(requestError));
      });
    return () => { active = false; };
  }, []);

  const eligibleEvents = events.filter((event) => ["ELIGIBLE", "LIKELY ELIGIBLE"].includes(event.eligibility_label)).length;

  async function handleSave(event) {
    try {
      const updated = await setEventSaved(event.id, !event.is_saved);
      setEvents((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (requestError) {
      setError(getApiError(requestError));
    }
  }

  return (
    <section className="content">

      {/* WELCOME */}
      <div className="welcome">
        <div>
          <p className="eyebrow">
            <Sparkles size={15} /> YOUR OPPORTUNITY RADAR
          </p>

          <h1>{profile?.student_name && profile.student_name !== "Student" ? `Find your next big opportunity, ${profile.student_name.split(" ")[0]}.` : "Find your next big opportunity."}</h1>

          <p className="subtitle">
            {profile?.interests?.length
              ? `Live opportunities selected for ${profile.interests.slice(0, 3).join(", ")}.`
              : "Discover hackathons, competitions and tech events tailored to your interests."}
          </p>
        </div>

        <button
          className="primary-button"
          onClick={() => navigate("/discover")}
        >
          <Search size={17} />
          Discover Events
          <ArrowUpRight size={17} />
        </button>
      </div>

      {/* STATISTICS */}
      <div className="stats-grid">

        <div className="stat-card">
          <div className="stat-top">
            <span>Upcoming Events</span>
            <CalendarDays size={19} />
          </div>
          <h2>{events.length}</h2>
          <p>From live source pages</p>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Eligible Events</span>
            <Trophy size={19} />
          </div>
          <h2>{eligibleEvents}</h2>
          <p>Eligibility details found</p>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Closing Soon</span>
            <Clock size={19} />
          </div>
          <h2>{closingSoon}</h2>
          <p>Next 14 days</p>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Online Events</span>
            <Globe size={19} />
          </div>
          <h2>{events.filter((event) => ["Online", "Hybrid"].includes(event.event_format)).length}</h2>
          <p>Accessible remotely</p>
        </div>

      </div>

      {/* DISCOVERY SECTION */}
      <div className="section-heading">
        <div>
          <h2>Discover opportunities</h2>
          <p>Find events that match your interests.</p>
        </div>

        <button
          className="text-button"
          onClick={() => navigate("/discover")}
        >
          View all <ChevronRight size={16} />
        </button>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}

      <div className="discovery-panel">

        <div className="discovery-icon">
          <Sparkles size={25} />
        </div>

        <div className="discovery-text">
          <h3>Your next opportunity is out there.</h3>

          <p>
            Let our AI agent search Devfolio, Unstop, Luma
            and other live sources to find opportunities
            you can participate in.
          </p>
        </div>

        <button
          className="primary-button"
          onClick={() => navigate("/discover")}
        >
          Start discovering <ArrowUpRight size={17} />
        </button>

      </div>

      {/* UPCOMING EVENTS */}
      <div className="section-heading">
        <div>
          <h2>Upcoming opportunities</h2>
          <p>{events.length ? "Verified from the latest live discovery session." : "Your discovered events will appear here."}</p>
        </div>
        {!!events.length && (
          <button className="text-button" onClick={() => navigate("/discover")}>
            Browse radar <ChevronRight size={16} />
          </button>
        )}
      </div>

      {events.length ? (
        <div className="event-list">
          {events.slice(0, 3).map((event) => <EventCard key={event.id} event={event} onToggleSave={handleSave} />)}
        </div>
      ) : <div className="empty-state">

        <div className="empty-icon">
          <CalendarDays size={30} />
        </div>

        <h3>No events discovered yet</h3>

        <p>
          Run your first live search to populate your
          personalised event feed.
        </p>

        <button
          className="secondary-button"
          onClick={() => navigate("/discover")}
        >
          <Plus size={17} />
          Find opportunities
        </button>

      </div>}

      <footer>
        <span>EventRadar AI © 2026</span>
        <span>Powered by TinyFish</span>
      </footer>

    </section>
  );
}

export default Dashboard;
