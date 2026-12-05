import React, { useEffect, useState } from "react";
import api from "../services/api";

export default function Policies() {
  const [policies, setPolicies] = useState([]);
  const [form, setForm] = useState({ name: "", description: "", rules: "" });
  const [message, setMessage] = useState("");
  async function load() { setPolicies((await api.get("/policies")).data); }
  useEffect(() => { load(); }, []);
  async function add(e) {
    e.preventDefault();
    try {
      await api.post("/policies", { name: form.name.trim(), description: form.description.trim(), rules: form.rules.split("\n").map(r => r.trim()).filter(Boolean), enabled: true });
      setMessage("Policy created successfully.");
      setForm({ name: "", description: "", rules: "" });
      await load();
    } catch (e) {
      setMessage(e.response?.data?.detail || "Policy creation failed.");
    }
  }
  async function toggle(p) {
    try {
      await api.patch(`/policies/${p.id}`, { enabled: !p.enabled });
      setMessage(p.enabled ? "Policy disabled." : "Policy re-enabled.");
      await load();
    } catch (e) {
      setMessage(e.response?.data?.detail || "Policy update failed.");
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-[1fr_360px]">
      <section className="space-y-3">{policies.map(p => <div key={p.id} className="rounded-xl border border-slate-800 bg-slate-900 p-5"><div className="flex justify-between"><h2 className="font-semibold">{p.name}</h2><button onClick={() => toggle(p)} className={`rounded px-3 py-1 text-xs ${p.enabled ? "bg-green-900 text-green-300" : "bg-slate-700 text-slate-300"}`}>{p.enabled ? "Enabled" : "Disabled"}</button></div><p className="mt-2 text-sm text-slate-400">{p.description}</p><ul className="mt-3 list-disc pl-5 text-sm text-slate-300">{p.rules.map((r,i)=><li key={i}>{r}</li>)}</ul></div>)}</section>
      <section className="h-fit rounded-xl border border-slate-800 bg-slate-900 p-5"><h2 className="mb-4 font-semibold">Add policy</h2><form onSubmit={add} className="space-y-3"><input className="input" placeholder="Policy name" value={form.name} onChange={e=>setForm({...form,name:e.target.value})} required /><textarea className="input h-24" placeholder="Description" value={form.description} onChange={e=>setForm({...form,description:e.target.value})} required /><textarea className="input h-24" placeholder="Rules, one per line" value={form.rules} onChange={e=>setForm({...form,rules:e.target.value})} /><button className="w-full rounded-lg bg-cyan-500 py-2 font-semibold text-slate-950">Create policy</button>{message && <p className="text-sm text-cyan-300">{message}</p>}</form></section>
    </div>
  );
}
