import { useEffect, useMemo, useState } from "react";
import {
  ArrowDownToLine,
  Compass,
  LoaderCircle,
  Search,
  Sparkles,
} from "lucide-react";
import EventCard from "../components/EventCard";
import {
  discoverEvents,
  downloadEvents,
  fetchDiscovery,
  fetchEvents,
  fetchProfile,
  fetchSources,
  getApiError,
  saveProfile,
  setEventSaved,
} from "../services/api";

function Discover() {
  const [events, setEvents] = useState([]);
  const [sources, setSources] = useState([]);
  const [profile, setProfile] = useState(null);
  const [query, setQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [modeFilter, setModeFilter] = useState("all");
  const [eligibilityFilter, setEligibilityFilter] = useState("all");
  const [registrationFilter, setRegistrationFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("recommended");
  const [savedOnly, setSavedOnly] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [downloadError, setDownloadError] = useState("");
  const [discoveryProgress, setDiscoveryProgress] = useState(null);

  useEffect(() => {
    let active = true;
    const profileId = Number(window.localStorage.getItem("eventradarProfileId")) || 1;
    Promise.all([fetchEvents({ profile_id: profileId }), fetchProfile(profileId), fetchSources()])
      .then(([foundEvents, profile, availableSources]) => {
        if (!active) return;
        setEvents(foundEvents);
        setSources(availableSources);
        setProfile(profile);
        setNotice(profile.interests?.length ? "" : "Add your interests below to personalize event matches.");
      })
      .catch((requestError) => {
        if (active) setError(getApiError(requestError));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => { active = false; };
  }, []);

  const visibleEvents = useMemo(() => events.filter((event) => {
    if (savedOnly && !event.is_saved) return false;
    if (sourceFilter !== "all" && event.source_id !== sourceFilter) return false;
    if (modeFilter !== "all" && event.event_format !== modeFilter) return false;
    if (eligibilityFilter !== "all" && event.eligibility_label !== eligibilityFilter) return false;
    if (registrationFilter !== "all" && event.registration_status !== registrationFilter) return false;
    return true;
  }).sort((a, b) => {
    if (sortOrder === "date") return (a.start_at ? new Date(a.start_at).getTime() : Infinity) - (b.start_at ? new Date(b.start_at).getTime() : Infinity);
    if (sortOrder === "deadline") return (a.registration_deadline ? new Date(a.registration_deadline).getTime() : Infinity) - (b.registration_deadline ? new Date(b.registration_deadline).getTime() : Infinity);
    return b.relevance_score - a.relevance_score;
  }), [events, savedOnly, sourceFilter, modeFilter, eligibilityFilter, registrationFilter, sortOrder]);

  function updateProfile(event) {
    const { name, value, checked, type } = event.target;
    setProfile((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
  }

  async function handleDiscover(event) {
    event?.preventDefault();
    setIsDiscovering(true);
    setError("");
    setNotice("");
    try {
      if (profile) {
        const fields = ["interests", "skills"];
        const normalized = { ...profile };
        for (const field of fields) {
          if (typeof normalized[field] === "string") {
            normalized[field] = [...new Set(normalized[field].split(",").map((item) => item.trim()).filter(Boolean))];
          }
        }
        const saved = await saveProfile(normalized, profile.id);
        setProfile(saved);
      }
      const accepted = await discoverEvents({
        query: query.trim(),
        profile_id: profile?.id || Number(window.localStorage.getItem("eventradarProfileId")) || 1,
        search_window_days: Number(profile?.search_window_days || 60),
      });
      setDiscoveryProgress({ status: accepted.status, stage: accepted.stage, progress: accepted.progress, message: accepted.message, run_id: accepted.run_id });
      let result;
      for (let attempt = 0; attempt < 600; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 2000));
        result = await fetchDiscovery(accepted.run_id);
        setDiscoveryProgress(result);
        setSources((current) => current.map((source) => {
          const status = result.sources?.find((item) => item.source_id === source.id);
          return status ? { ...source, ...status } : source;
        }));
        if (["completed", "failed"].includes(result.status)) break;
      }
      if (!result || !["completed", "failed"].includes(result.status)) {
        setNotice(`Discovery is still running. Run ID: ${accepted.run_id}. Its status is preserved on the backend; you can check Source Monitor.`);
        return;
      }
      if (result.status === "failed") throw new Error(result.message || "TinyFish discovery failed.");
      const currentEvents = await fetchEvents({ profile_id: profile?.id || 1 });
      setEvents(currentEvents);
      const failedSources = result.sources.filter((source) => ["error", "partial"].includes(source.status));
      setNotice(
        failedSources.length
          ? `${result.message} Affected: ${failedSources.map((source) => source.source_name).join(", ")}.`
          : `${result.message} TinyFish usage: ${result.usage?.search_calls ?? 0} searches, ${result.usage?.fetch_urls ?? 0} fetched URLs, ${result.usage?.automation_runs ?? 0} automation runs${result.usage?.actual_consumption_available ? `; wallet debit $${result.usage.wallet_debit}` : "; exact wallet debit unavailable"}.`,
      );
    } catch (requestError) {
      setError(getApiError(requestError));
    } finally {
      setIsDiscovering(false);
    }
  }

  async function handleSave(event) {
    try {
      const updated = await setEventSaved(event.id, !event.is_saved);
      setEvents((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (requestError) {
      setError(getApiError(requestError));
    }
  }

  async function handleExport(format) {
    setDownloadError("");
    try {
      await downloadEvents(format, savedOnly);
    } catch (requestError) {
      setDownloadError(getApiError(requestError));
    }
  }

  return (
    <section className="content page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow"><Compass size={15} /> LIVE OPPORTUNITY RADAR</p>
          <h1>Discover events</h1>
          <p className="subtitle">Search official event pages live with TinyFish. Results are extracted, checked and ranked against your profile.</p>
        </div>
        <div className="export-actions" aria-label="Export events">
          <button className="secondary-button" type="button" onClick={() => handleExport("csv")}>
            <ArrowDownToLine size={16} /> CSV
          </button>
          <button className="secondary-button" type="button" onClick={() => handleExport("ics")}>
            <ArrowDownToLine size={16} /> Calendar
          </button>
          <button className="secondary-button" type="button" onClick={() => handleExport("json")}>
            <ArrowDownToLine size={16} /> JSON
          </button>
        </div>
      </div>

      <form className="search-panel" onSubmit={handleDiscover}>
        <div className="search-input-wrap">
          <Search size={18} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Optional focus, e.g. AI hackathons in India"
            aria-label="Discovery topic"
            maxLength={200}
          />
        </div>
        <button className="primary-button" type="submit" disabled={isDiscovering}>
          {isDiscovering ? <LoaderCircle className="spin" size={17} /> : <Sparkles size={17} />}
          {isDiscovering ? "Searching live sources…" : "Run live discovery"}
        </button>
      </form>

      {profile && (
        <details className="profile-discovery-settings" open>
          <summary>Student profile and search preferences</summary>
          <div className="form-grid compact-form-grid">
            <label><span>Institution</span><input name="university" value={profile.university || ""} onChange={updateProfile} maxLength={150} /></label>
            <label><span>Academic year / degree</span><input name="degree_year" value={profile.degree_year || ""} onChange={updateProfile} maxLength={80} placeholder="B.Tech, first year" /></label>
            <label><span>Interests</span><input name="interests" value={Array.isArray(profile.interests) ? profile.interests.join(", ") : profile.interests || ""} onChange={updateProfile} placeholder="AI, Web, FinTech" /></label>
            <label><span>Skills</span><input name="skills" value={Array.isArray(profile.skills) ? profile.skills.join(", ") : profile.skills || ""} onChange={updateProfile} placeholder="Python, React" /></label>
            <label><span>Preferred team size</span><input name="team_size" value={profile.team_size || ""} onChange={updateProfile} placeholder="e.g. 3" maxLength={30} /></label>
            <label><span>Location</span><input name="location" value={profile.location || ""} onChange={updateProfile} maxLength={150} /></label>
            <label><span>Search window</span><select name="search_window_days" value={profile.search_window_days || 60} onChange={updateProfile}><option value={30}>Next 30 days</option><option value={60}>Next 60 days</option><option value={90}>Next 90 days</option><option value={180}>Next 180 days</option></select></label>
            <label><span>Participation mode</span><select name="participation_mode" value={profile.participation_mode || "Any"} onChange={updateProfile}><option>Any</option><option>Online</option><option>In person</option><option>Hybrid</option></select></label>
          </div>
          <label className="checkbox-row"><input type="checkbox" name="open_to_remote" checked={Boolean(profile.open_to_remote)} onChange={updateProfile} /><span><strong>Include remote events</strong></span></label>
        </details>
      )}

      {discoveryProgress && isDiscovering && (
        <div className="discovery-progress" role="status" aria-live="polite">
          <div><strong>{discoveryProgress.message}</strong><span>{discoveryProgress.stage} · {discoveryProgress.progress}%</span></div>
          <progress max="100" value={discoveryProgress.progress || 0} />
        </div>
      )}

      <div className="source-list">
        <span className="source-list-label">OFFICIAL SOURCES</span>
        {sources.map((source) => (
          <a key={source.id} href={source.homepage} target="_blank" rel="noreferrer">
            {source.name}
          </a>
        ))}
      </div>

      {(error || downloadError) && (
        <div className="notice notice-error" role="alert">
          {error || downloadError}
          {!error && <button type="button" onClick={() => setDownloadError("")}>Dismiss</button>}
        </div>
      )}
      {notice && <div className="notice notice-info" role="status">{notice}</div>}

      <div className="results-toolbar">
        <div>
          <h2>{savedOnly ? "Saved opportunities" : "Verified opportunities"}</h2>
          <p>{visibleEvents.length} event{visibleEvents.length === 1 ? "" : "s"} in your radar</p>
        </div>
        <div className="result-filters">
          <select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)} aria-label="Filter by source">
            <option value="all">All sources</option>
            {sources.map((source) => <option value={source.id} key={source.id}>{source.name}</option>)}
          </select>
          <select value={modeFilter} onChange={(event) => setModeFilter(event.target.value)} aria-label="Filter by event mode"><option value="all">Any mode</option><option>Online</option><option>In person</option><option>Hybrid</option></select>
          <select value={eligibilityFilter} onChange={(event) => setEligibilityFilter(event.target.value)} aria-label="Filter by eligibility"><option value="all">Any eligibility</option><option>ELIGIBLE</option><option>LIKELY ELIGIBLE</option><option>UNCLEAR</option><option>NOT ELIGIBLE</option></select>
          <select value={registrationFilter} onChange={(event) => setRegistrationFilter(event.target.value)} aria-label="Filter by registration status"><option value="all">Any registration</option><option>OPEN</option><option>CLOSED</option><option>CANCELLED</option><option>UNVERIFIED</option></select>
          <select value={sortOrder} onChange={(event) => setSortOrder(event.target.value)} aria-label="Sort events"><option value="recommended">Recommended</option><option value="date">Event date</option><option value="deadline">Registration deadline</option></select>
          <button
            className={`filter-toggle ${savedOnly ? "active" : ""}`}
            type="button"
            onClick={() => setSavedOnly((current) => !current)}
          >
            Saved only
          </button>
        </div>
      </div>

      {isLoading ? (
        <div className="loading-state"><LoaderCircle className="spin" size={22} /> Connecting to your event radar…</div>
      ) : visibleEvents.length ? (
        <div className="event-list">
          {visibleEvents.map((event) => <EventCard key={event.id} event={event} onToggleSave={handleSave} />)}
        </div>
      ) : (
        <div className="empty-state page-empty">
          <div className="empty-icon"><Compass size={28} /></div>
          <h3>{savedOnly ? "No saved events yet" : "Your radar is ready"}</h3>
          <p>{savedOnly ? "Save an opportunity to keep it close and export it." : "Run a live discovery session to find current opportunities from Devfolio, Unstop, Luma and community sources."}</p>
          {!savedOnly && <button className="primary-button" type="button" onClick={handleDiscover} disabled={isDiscovering}>
            <Sparkles size={16} /> {isDiscovering ? "Searching…" : "Discover now"}
          </button>}
        </div>
      )}

      <footer>
        <span>EventRadar AI © 2026</span>
        <span>Live discovery powered by TinyFish</span>
      </footer>
    </section>
  );
}

export default Discover;
