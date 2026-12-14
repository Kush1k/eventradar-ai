import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 180000,
});

export async function fetchEvents(options = {}) {
  const { data } = await api.get("/events", { params: options });
  return data;
}

export async function fetchProfile(profileId = null) {
  const { data } = profileId
    ? await api.get(`/profiles/${profileId}`)
    : await api.get("/profile");
  return data;
}

export async function fetchProfiles() {
  const { data } = await api.get("/profiles");
  return data;
}

export async function fetchSources() {
  const { data } = await api.get("/sources");
  return data;
}

export async function fetchSourceHealth() {
  const { data } = await api.get("/source-health");
  return data;
}

export async function saveProfile(profile, profileId = null) {
  const { data } = profileId
    ? await api.put(`/profiles/${profileId}`, profile)
    : await api.put("/profile", profile);
  return data;
}

export async function createProfile(profile) {
  const { data } = await api.post("/profiles", profile);
  return data;
}

export async function discoverEvents(payload = {}) {
  const body = typeof payload === "string"
    ? { query: payload || null }
    : { ...payload, query: payload.query || null };
  const { data } = await api.post("/discover", body);
  return data;
}

export async function fetchDiscovery(runId) {
  const { data } = await api.get(`/discover/${encodeURIComponent(runId)}`);
  return data;
}

export async function fetchDiscoveryRuns() {
  const { data } = await api.get("/discovery-runs");
  return data;
}

export async function fetchTinyFishUsage() {
  const { data } = await api.get("/tinyfish/usage");
  return data;
}

export async function setEventSaved(eventId, saved) {
  const { data } = await api.put(`/events/${eventId}/save`, { saved });
  return data;
}

export async function downloadEvents(format, savedOnly = false) {
  let data;
  try {
    ({ data } = await api.get("/events/export", {
      params: { format, saved_only: savedOnly },
      responseType: "blob",
    }));
  } catch (error) {
    if (error.response?.data instanceof Blob) {
      const message = await error.response.data.text();
      try {
        error.response.data = JSON.parse(message);
      } catch {
        error.message = message || error.message;
      }
    }
    throw error;
  }
  const extensions = { csv: "csv", json: "json", ics: "ics" };
  const objectUrl = URL.createObjectURL(data);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = `eventradar-events.${extensions[format] || format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export function getApiError(error) {
  const detail = error?.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  if (typeof detail === "string") return detail;
  if (detail) return JSON.stringify(detail);
  return error?.message || "Something went wrong. Please try again.";
}
