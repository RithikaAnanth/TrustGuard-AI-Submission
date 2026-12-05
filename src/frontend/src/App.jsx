import React, { lazy, Suspense, useEffect, useState } from "react";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Calls = lazy(() => import("./pages/Calls"));
const Policies = lazy(() => import("./pages/Policies"));

const tabs = [
  ["dashboard", "Overview"],
  ["calls", "Calls & Upload"],
  ["policies", "Policies"],
];

export default function App() {
  const [tab, setTab] = useState("dashboard");
  const [theme, setTheme] = useState(() => localStorage.getItem("trustguard-theme") || "light");
  useEffect(() => {
    const syncHash = () => {
      if (window.location.hash.startsWith("#/calls/")) setTab("calls");
    };
    syncHash();
    window.addEventListener("hashchange", syncHash);
    return () => window.removeEventListener("hashchange", syncHash);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("trustguard-theme", theme);
  }, [theme]);

  return (
    <div className="min-h-screen" style={{ background: "var(--page-bg)", color: "var(--text)" }}>
      <header className="border-b" style={{ borderColor: "var(--border)", background: "var(--surface)" }}>
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div><h1 className="text-xl font-bold text-cyan-400">TrustGuard AI</h1><p className="text-xs text-slate-400">Voice Agent Safety Monitor</p></div>
          <nav className="flex gap-2">
            {tabs.map(([key, label]) => (
              <button key={key} onClick={() => setTab(key)} className={`rounded-lg px-4 py-2 text-sm ${tab === key ? "bg-cyan-500 text-slate-950" : "text-slate-300 hover:bg-slate-800"}`}>{label}</button>
            ))}
            <button
              type="button"
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
              className="rounded-lg border px-3 py-2 text-sm"
              style={{ borderColor: "var(--border)", color: "var(--text)", background: "var(--surface-soft)" }}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
            >
              {theme === "light" ? "Dark" : "Light"}
            </button>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8">
        <Suspense fallback={<p style={{ color: "var(--text-muted)" }}>Loading...</p>}>
          {tab === "dashboard" && <Dashboard />}
          {tab === "calls" && <Calls />}
          {tab === "policies" && <Policies />}
        </Suspense>
      </main>
    </div>
  );
}
