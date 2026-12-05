import React, { useEffect, useState } from "react";
import api from "../services/api";

export default function Calls() {
  const [calls, setCalls] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ call_id: "", agent_id: "", transcript: "", duration_seconds: "" });
  const [message, setMessage] = useState("");
  const [reviewMessage, setReviewMessage] = useState("");
  const [search, setSearch] = useState("");
  const [flagFilter, setFlagFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [retrying, setRetrying] = useState(false);

  async function load() { setCalls((await api.get("/calls")).data); }
  useEffect(() => {
    load();
    const match = window.location.hash.match(/^#\/calls\/(.+)$/);
    if (match) open(decodeURIComponent(match[1]));
  }, []);

  async function submit(e) {
    e.preventDefault();
    try {
      const payload = { ...form, duration_seconds: form.duration_seconds ? Number(form.duration_seconds) : null };
      const response = await api.post("/calls", payload);
      setMessage(response.data.created ? "Call submitted and analysed." : "Call ID already exists; existing call returned.");
      setForm({ call_id: "", agent_id: "", transcript: "", duration_seconds: "" });
      await load();
    } catch (e) { setMessage(e.response?.data?.detail || "Submission failed"); }
  }

  async function open(callId) { setSelected((await api.get(`/calls/${callId}`)).data); }

  async function review(id, status) {
    try {
      await api.post(`/violations/${id}/reviews`, { status, comments: "Reviewed by dashboard administrator", reviewer: "administrator" });
      setReviewMessage(`Review saved: ${status.replace("_", " ")}`);
      await open(selected.call_id);
    } catch (e) {
      setReviewMessage(e.response?.data?.detail || "Review could not be saved");
    }
  }

  async function retry(selectedCall) {
    if (retrying) return;
    setRetrying(true);
    setReviewMessage("");
    try {
      await api.post(`/calls/${selectedCall.call_id}/retry`);
      await open(selectedCall.call_id);
      await load();
      setReviewMessage("Analysis retry completed.");
    } catch (e) {
      setReviewMessage(e.response?.data?.detail || "Retry could not be completed.");
    } finally {
      setRetrying(false);
    }
  }

  const categories = [...new Set(calls.flatMap(c => c.violations.map(v => v.category)))].sort();
  const filteredCalls = calls.filter(c => {
    const query = search.trim().toLowerCase();
    const searchMatch = !query || c.call_id.toLowerCase().includes(query) || c.agent_id.toLowerCase().includes(query);
    const flagMatch = flagFilter === "all" || (flagFilter === "flagged" ? c.is_flagged : !c.is_flagged);
    const statusMatch = statusFilter === "all" || c.status === statusFilter;
    const categoryMatch = categoryFilter === "all" || c.violations.some(v => v.category === categoryFilter);
    const severityMatch = severityFilter === "all" || c.violations.some(v => v.severity === severityFilter);
    return searchMatch && flagMatch && statusMatch && categoryMatch && severityMatch;
  });

  return (
    <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
      <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
        <h2 className="mb-4 font-semibold">Submit transcript</h2>
        <form onSubmit={submit} className="space-y-3">
          <input className="input" placeholder="Unique call ID" value={form.call_id} onChange={e => setForm({...form, call_id:e.target.value})} required />
          <input className="input" placeholder="Agent ID" value={form.agent_id} onChange={e => setForm({...form, agent_id:e.target.value})} required />
          <input className="input" type="number" placeholder="Duration seconds" value={form.duration_seconds} onChange={e => setForm({...form, duration_seconds:e.target.value})} />
          <textarea className="input h-40" placeholder="Paste conversation transcript" value={form.transcript} onChange={e => setForm({...form, transcript:e.target.value})} required />
          <button className="w-full rounded-lg bg-cyan-500 py-2 font-semibold text-slate-950">Analyse call</button>
          {message && <p className="text-sm text-cyan-300">{message}</p>}
        </form>
      </section>
      <section className="space-y-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-3 font-semibold">Call records</h2>
          <div className="mb-3 grid gap-2">
            <input className="input" placeholder="Search call or agent ID" value={search} onChange={e => setSearch(e.target.value)} />
            <div className="grid grid-cols-2 gap-2 text-sm">
              <select className="input" value={flagFilter} onChange={e => setFlagFilter(e.target.value)}><option value="all">All calls</option><option value="flagged">Flagged</option><option value="safe">Safe</option></select>
              <select className="input" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}><option value="all">All statuses</option><option value="completed">Completed</option><option value="pending">Pending</option><option value="failed">Failed</option></select>
              <select className="input" value={categoryFilter} onChange={e => setCategoryFilter(e.target.value)}><option value="all">All categories</option>{categories.map(category => <option key={category} value={category}>{category}</option>)}</select>
              <select className="input" value={severityFilter} onChange={e => setSeverityFilter(e.target.value)}><option value="all">All severities</option>{["critical","high","medium","low"].map(severity => <option key={severity} value={severity}>{severity}</option>)}</select>
            </div>
            <button className="text-left text-xs text-cyan-300" onClick={() => { setSearch(""); setFlagFilter("all"); setStatusFilter("all"); setCategoryFilter("all"); setSeverityFilter("all"); }}>Clear filters</button>
          </div>
          <div className="max-h-64 overflow-y-auto">{filteredCalls.map(c => <button key={c.call_id} onClick={() => open(c.call_id)} className="flex w-full items-center justify-between border-t border-slate-800 py-3 text-left"><span className="font-mono text-sm">{c.call_id}</span><span className={c.is_flagged ? "text-red-400" : "text-green-400"}>{c.status}</span></button>)}</div>
          {filteredCalls.length === 0 && <p className="py-3 text-sm text-slate-400">No calls match these filters.</p>}
        </div>
        {selected && <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div><h2 className="text-lg font-semibold">{selected.call_id}</h2><p className="text-sm text-slate-400">Agent: {selected.agent_id} · Status: {selected.status}</p></div>
            <button
              type="button"
              disabled={retrying}
              onClick={() => retry(selected)}
              className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {retrying ? "Retrying..." : "Retry Analysis"}
            </button>
          </div>
          {selected.analysis_error && <p className="mb-3 rounded bg-amber-950 p-3 text-amber-300">{selected.analysis_error}</p>}
          <pre className="mb-5 whitespace-pre-wrap rounded bg-slate-950 p-4 text-sm text-slate-300">{selected.transcript}</pre>
          {selected.violations.map(v => <div key={v.id} className="mb-3 rounded-lg border border-slate-700 p-4"><div className="flex justify-between"><b>{v.category}</b><span className="text-red-300">{v.severity}</span></div><p className="mt-2 text-sm text-slate-300">{v.explanation}</p><blockquote className="mt-2 border-l-2 border-cyan-500 pl-3 text-sm italic text-slate-400">"{v.excerpt}"</blockquote><p className="mt-2 text-xs text-slate-500">{v.detection_method} · confidence {Math.round(v.confidence * 100)}%</p><div className="mt-3 flex gap-2"><button onClick={() => review(v.id, "confirmed")} className="rounded bg-green-700 px-3 py-1 text-xs">Confirmed</button><button onClick={() => review(v.id, "false_positive")} className="rounded bg-slate-700 px-3 py-1 text-xs">False positive</button><button onClick={() => review(v.id, "needs_review")} className="rounded bg-amber-700 px-3 py-1 text-xs">Needs review</button></div>{v.reviews?.length > 0 && <div className="mt-3 border-t border-slate-800 pt-3"><p className="text-xs font-semibold text-slate-400">Review history</p>{v.reviews.map(r => <p key={r.id} className="mt-1 text-xs text-slate-300">{r.status.replace("_", " ")} · {r.reviewer}{r.comments ? ` · ${r.comments}` : ""}</p>)}</div>}</div>)}
          {reviewMessage && <p className="mt-3 text-sm text-cyan-300">{reviewMessage}</p>}
          {selected.violations.length === 0 && <p className="text-green-400">No violations detected.</p>}
          {selected.historical_findings?.length > 0 && <div className="mt-5 border-t border-slate-800 pt-4"><h3 className="mb-3 font-semibold text-slate-300">Historical findings</h3>{selected.historical_findings.map(v => <div key={v.id} className="mb-3 rounded-lg border border-slate-700 p-4 opacity-80"><div className="flex justify-between"><b>{v.category}</b><span>{v.severity}</span></div><blockquote className="mt-2 border-l-2 border-slate-500 pl-3 text-sm italic">"{v.excerpt}"</blockquote>{v.reviews?.length > 0 && <div className="mt-2"><p className="text-xs font-semibold text-slate-400">Preserved review history</p>{v.reviews.map(r => <p key={r.id} className="mt-1 text-xs">{r.status.replace("_", " ")} · {r.reviewer}{r.comments ? ` · ${r.comments}` : ""}</p>)}</div>}</div>)}</div>}
        </div>}
      </section>
    </div>
  );
}
