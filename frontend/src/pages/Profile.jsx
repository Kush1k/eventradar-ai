import { useEffect, useState } from "react";
import { LoaderCircle, Plus, Save, UserRound } from "lucide-react";
import { createProfile, fetchProfile, fetchProfiles, getApiError, saveProfile } from "../services/api";

function listToText(values = []) {
  return values.join(", ");
}

function textToList(value) {
  return [...new Set(value.split(",").map((item) => item.trim()).filter(Boolean))];
}

function Profile() {
  const [form, setForm] = useState({
    student_name: "Student",
    university: "VIT Vellore",
    degree_year: "",
    interests: [],
    skills: [],
    location: "Vellore, India",
    open_to_remote: true,
    team_size: "",
    participation_mode: "Any",
    search_window_days: 60,
  });
  const [interestsText, setInterestsText] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [profiles, setProfiles] = useState([]);
  const [selectedId, setSelectedId] = useState(() => Number(window.localStorage.getItem("eventradarProfileId")) || 1);
  const [loadedProfileId, setLoadedProfileId] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    fetchProfiles()
      .then((result) => {
        if (!active) return;
        setProfiles(result);
        const selected = result.some((item) => item.id === selectedId) ? selectedId : result[0]?.id || 1;
        setSelectedId(selected);
        window.localStorage.setItem("eventradarProfileId", String(selected));
      })
      .catch((requestError) => { if (active) setError(getApiError(requestError)); });
    return () => { active = false; };
  }, [selectedId]);

  useEffect(() => {
    if (!profiles.length) return undefined;
    if (!profiles.some((item) => item.id === selectedId)) return undefined;
    let active = true;
    fetchProfile(selectedId)
      .then((profile) => {
        if (!active) return;
        setForm(profile);
        setInterestsText(listToText(profile.interests));
        setSkillsText(listToText(profile.skills));
        setLoadedProfileId(profile.id);
      })
      .catch((requestError) => {
        if (!active) return;
        setError(getApiError(requestError));
        setLoadedProfileId(selectedId);
      });
    return () => { active = false; };
  }, [profiles, selectedId]);

  function updateField(event) {
    const { name, value, checked, type } = event.target;
    setForm((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSaving(true);
    setError("");
    setNotice("");
    try {
      const profile = await saveProfile({
        ...form,
        interests: textToList(interestsText),
        skills: textToList(skillsText),
      }, selectedId);
      setForm(profile);
      setProfiles((current) => current.map((item) => item.id === profile.id ? profile : item));
      setInterestsText(listToText(profile.interests));
      setSkillsText(listToText(profile.skills));
      setNotice("Your profile and opportunity preferences have been saved.");
    } catch (requestError) {
      setError(getApiError(requestError));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleCreateProfile() {
    setError("");
    try {
      const created = await createProfile({
        student_name: `Student profile ${profiles.length + 1}`,
        university: "VIT Vellore",
        degree_year: "",
        interests: [],
        skills: [],
        location: "Vellore, India",
        open_to_remote: true,
        team_size: "",
        participation_mode: "Any",
        search_window_days: 60,
      });
      setProfiles((current) => [...current, created]);
      setSelectedId(created.id);
      window.localStorage.setItem("eventradarProfileId", String(created.id));
      setNotice("New profile created. Add a name, year and interests, then save.");
    } catch (requestError) {
      setError(getApiError(requestError));
    }
  }

  if (!profiles.length || loadedProfileId !== selectedId) {
    return <section className="content page-content"><div className="loading-state"><LoaderCircle className="spin" size={22} /> Loading your profile…</div></section>;
  }

  return (
    <section className="content page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow"><UserRound size={15} /> YOUR OPPORTUNITY PROFILE</p>
          <h1>Student profile</h1>
          <p className="subtitle">Tell EventRadar what you’re looking for. Your preferences personalize match scores and discovery.</p>
        </div>
        <div className="profile-picker">
          <select value={selectedId} onChange={(event) => {
            const id = Number(event.target.value);
            setSelectedId(id);
            window.localStorage.setItem("eventradarProfileId", String(id));
          }} aria-label="Select student profile">
            {profiles.map((item) => <option key={item.id} value={item.id}>{item.student_name} · {item.university}</option>)}
          </select>
          <button className="secondary-button" type="button" onClick={handleCreateProfile}><Plus size={15} /> Add profile</button>
        </div>
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status">{notice}</div>}

      <form className="profile-form" onSubmit={handleSubmit}>
        <div className="form-section-heading">
          <div className="profile-avatar"><UserRound size={22} /></div>
          <div><h2>About you</h2><p>Used only to personalize your event feed.</p></div>
        </div>
        <div className="form-grid">
          <label>
            <span>Your name</span>
            <input name="student_name" value={form.student_name} onChange={updateField} required maxLength={100} />
          </label>
          <label>
            <span>University</span>
            <input name="university" value={form.university} onChange={updateField} required maxLength={150} />
          </label>
          <label>
            <span>Degree / year</span>
            <input name="degree_year" value={form.degree_year} onChange={updateField} placeholder="e.g. B.Tech CSE · 2nd year" maxLength={80} />
          </label>
          <label>
            <span>Preferred location</span>
            <input name="location" value={form.location} onChange={updateField} maxLength={150} />
          </label>
          <label>
            <span>Preferred team size</span>
            <input name="team_size" value={form.team_size || ""} onChange={updateField} placeholder="e.g. 3" maxLength={30} />
          </label>
          <label>
            <span>Participation mode</span>
            <select name="participation_mode" value={form.participation_mode || "Any"} onChange={updateField}>
              <option>Any</option><option>Online</option><option>In person</option><option>Hybrid</option>
            </select>
          </label>
          <label>
            <span>Search time window</span>
            <select name="search_window_days" value={form.search_window_days || 60} onChange={updateField}>
              <option value={30}>Next 30 days</option><option value={60}>Next 60 days</option><option value={90}>Next 90 days</option><option value={180}>Next 180 days</option>
            </select>
          </label>
          <label className="form-wide">
            <span>Areas of interest</span>
            <input value={interestsText} onChange={(event) => setInterestsText(event.target.value)} placeholder="AI, Web3, open source, robotics" />
            <small>Separate topics with commas.</small>
          </label>
          <label className="form-wide">
            <span>Skills</span>
            <input value={skillsText} onChange={(event) => setSkillsText(event.target.value)} placeholder="Python, React, cloud computing" />
            <small>Used to find opportunities that fit what you can build.</small>
          </label>
        </div>
        <label className="checkbox-row">
          <input type="checkbox" name="open_to_remote" checked={form.open_to_remote} onChange={updateField} />
          <span><strong>Include online and remote events</strong><small>Show opportunities you can join from anywhere.</small></span>
        </label>
        <div className="profile-form-footer">
          <p>Eligibility details are based on event-source information. Always confirm requirements with the organizer.</p>
          <button className="primary-button" type="submit" disabled={isSaving}>
            {isSaving ? <LoaderCircle className="spin" size={16} /> : <Save size={16} />}
            {isSaving ? "Saving…" : "Save preferences"}
          </button>
        </div>
      </form>
    </section>
  );
}

export default Profile;
