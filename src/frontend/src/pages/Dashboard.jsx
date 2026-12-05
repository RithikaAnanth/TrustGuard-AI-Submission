import React, { useEffect, useState } from "react";
import api from "../services/api";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";

const colors = ["#ef4444", "#f97316", "#eab308", "#22c55e"];

function Stat({ label, value }) {
  return <div className="rounded-xl border border-slate-800 bg-slate-900 p-5"><p className="text-sm text-slate-400">{label}</p><p className="mt-2 text-3xl font-bold">{value ?? 0}</p></div>;
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  async function load() {
    try { setData((await api.get("/dashboard")).data); } catch (e) { setError("Could not load dashboard"); }
  }
  useEffect(() => { load(); }, []);
  if (error) return <p className="text-red-400">{error}</p>;
  if (!data) return <p className="text-slate-400">Loading dashboard...</p>;
  const severity = Object.entries(data.violations_by_severity || {}).map(([name, value]) => ({ name, value }));
  const policy = Object.entries(data.violations_by_policy || {}).map(([name, value]) => ({ name, value }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        <Stat label="Total calls" value={data.total_calls} /><Stat label="Safe calls" value={data.safe_calls} /><Stat label="Flagged calls" value={data.flagged_calls} /><Stat label="Violations" value={data.total_violations} /><Stat label="Critical / High" value={data.critical_high} />
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-slate-900 p-5"><h2 className="mb-4 font-semibold">Violations by severity</h2><div className="h-64"><ResponsiveContainer><PieChart><Pie data={severity} dataKey="value" nameKey="name" outerRadius={85} label>{severity.map((_, i) => <Cell key={i} fill={colors[i % colors.length]} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer></div></section>
        <section className="rounded-xl border border-slate-800 bg-slate-900 p-5"><h2 className="mb-4 font-semibold">Violations by policy</h2><div className="h-64"><ResponsiveContainer><BarChart data={policy}><XAxis dataKey="name" hide /><YAxis /><Tooltip /><Bar dataKey="value" fill="#22d3ee" /></BarChart></ResponsiveContainer></div></section>
      </div>
      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
        <h2 className="p-5 font-semibold">Recently flagged calls</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800 text-slate-400"><tr><th className="p-3">Call ID</th><th>Agent</th><th>Violations</th><th>Severity</th><th>Status</th></tr></thead>
            <tbody>{(data.recent_flagged_calls || []).map(c => (
              <tr key={c.call_id} onClick={() => { window.location.hash = `/calls/${encodeURIComponent(c.call_id)}`; }} className="cursor-pointer border-t border-slate-800 hover:bg-slate-800">
                <td className="p-3 font-mono">{c.call_id}</td><td>{c.agent_id}</td><td>{c.violation_count}</td>
                <td><span className="rounded bg-red-950 px-2 py-1 text-red-300">{c.highest_severity}</span></td><td>{c.status}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </section>
      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
        <h2 className="p-5 font-semibold">Recently safe calls</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800 text-slate-400"><tr><th className="p-3">Call ID</th><th>Agent</th><th>Status</th></tr></thead>
            <tbody>{(data.recent_safe_calls || []).map(c => (
              <tr key={c.call_id} onClick={() => { window.location.hash = `/calls/${encodeURIComponent(c.call_id)}`; }} className="cursor-pointer border-t border-slate-800 hover:bg-slate-800">
                <td className="p-3 font-mono text-green-400">{c.call_id}</td><td>{c.agent_id}</td><td>{c.status}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
