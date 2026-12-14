import { useCallback, useEffect, useState } from "react";
import { Activity, LoaderCircle, RefreshCw } from "lucide-react";
import { fetchDiscoveryRuns, fetchSourceHealth, fetchTinyFishUsage, getApiError } from "../services/api";

function formatTimestamp(value) {
  if (!value) return "Not checked yet";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? "Not checked yet" : parsed.toLocaleString();
}

function Sources() {
  const [sources, setSources] = useState([]);
  const [runs, setRuns] = useState([]);
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setError("");
    try {
      const [sourceData, runData, usageData] = await Promise.all([
        fetchSourceHealth(), fetchDiscoveryRuns(), fetchTinyFishUsage(),
      ]);
      setSources(sourceData);
      setRuns(runData);
      setUsage(usageData);
    } catch (requestError) {
      setError(getApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initial = window.setTimeout(refresh, 0);
    const timer = window.setInterval(refresh, 10000);
    return () => {
      window.clearTimeout(initial);
      window.clearInterval(timer);
    };
  }, [refresh]);

  return (
    <section className="content page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow"><Activity size={15} /> LIVE SOURCE OPERATIONS</p>
          <h1>Source monitor</h1>
          <p className="subtitle">See retrieval health, last checked times, TinyFish run activity and usage for this backend.</p>
        </div>
        <button className="secondary-button" type="button" onClick={refresh}><RefreshCw size={15} /> Refresh</button>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {usage && (
        <div className="usage-card">
          <div><strong>TinyFish wallet</strong><span>{usage.available ? `${usage.balance} ${usage.currency || "USD"}` : usage.reason || "Balance unavailable"}</span></div>
          <small>Usage figures are reported only when the authenticated TinyFish wallet API returns them. This app never tops up the wallet.</small>
        </div>
      )}

      <div className="source-monitor-grid">
        {loading ? <div className="loading-state"><LoaderCircle className="spin" size={22} /> Loading source status…</div> : sources.map((source) => (
          <article className="source-monitor-card" key={source.id}>
            <div className="source-monitor-top"><div><strong>{source.name}</strong><small>{source.id}</small></div><span className={`status-pill status-${(source.status || "not_checked").toLowerCase().replaceAll("_", "-")}`}>{(source.status || "not checked").replaceAll("_", " ")}</span></div>
            <p>{source.message}</p>
            <div className="source-monitor-meta"><span>{source.found || 0} events</span><span>{formatTimestamp(source.retrieved_at)}</span></div>
            <a href={source.homepage} target="_blank" rel="noreferrer">Open source</a>
          </article>
        ))}
      </div>

      <div className="section-heading source-run-heading"><div><h2>Recent discovery runs</h2><p>Search, Fetch and any TinyAgent fallback runs are recorded here.</p></div></div>
      {runs.length ? <div className="source-run-list">{runs.map((run) => (
        <article className="source-run-row" key={run.run_id}>
          <div><strong>{run.status}</strong><span>{run.stage} · {run.progress}%</span></div>
          <p>{run.message}</p>
          <small>{formatTimestamp(run.created_at)} · {run.event_count} events</small>
          {run.usage && <small>{run.usage.search_calls || 0} searches · {run.usage.fetch_urls || 0} fetched URLs · {run.usage.automation_runs || 0} automations{run.usage.actual_consumption_available ? ` · wallet debit $${run.usage.wallet_debit}` : " · exact debit unavailable"}</small>}
        </article>
      ))}</div> : !loading && <div className="empty-state page-empty"><h3>No runs yet</h3><p>Start a live discovery from Discover Events to see source activity here.</p></div>}
    </section>
  );
}

export default Sources;
