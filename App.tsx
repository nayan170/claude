import { useEffect, useState, useCallback } from "react";
import { api, getToken, setToken, Dash, Project, Character, Provider, Ev } from "./api";

const NAV: [string, string, number][] = [
  ["dashboard","Dashboard",1],["projects","Projects",1],["script","Script Writer",2],["storyboard","Storyboard",2],
  ["characters","Character Studio",3],["voices","Voice Studio",3],["images","Image Generation",4],["animation","Animation",5],
  ["audio","Audio",6],["editor","Video Editor",7],["agents","Agent Activity",1],["exports","Export Center",7],["settings","Providers & Hardware",1]];
const PHASE_DONE = 1;

const Card = ({ title, children, right }: { title?: string; children: React.ReactNode; right?: React.ReactNode }) => (
  <section className="rounded-md border border-line bg-slate p-5">
    {title && <div className="mb-3 flex items-center justify-between"><h2 className="font-display text-lg font-bold">{title}</h2>{right}</div>}{children}</section>);
const Stat = ({ label, value }: { label: string; value: string | number }) => (
  <div className="border-l-4 border-signal pl-3"><div className="font-display text-3xl font-bold">{value}</div><div className="text-sm text-ink/70">{label}</div></div>);
const Err = ({ m }: { m: string }) => m ? <p role="alert" className="mt-2 text-sm text-fail">{m}</p> : null;
const mb = (b: number) => b > 1e9 ? (b / 1e9).toFixed(2) + " GB" : (b / 1e6).toFixed(1) + " MB";

function Dashboard() {
  const [d, setD] = useState<Dash>(); const [p, setP] = useState<Provider[]>([]); const [e, setE] = useState("");
  useEffect(() => { Promise.all([api<Dash>("/api/dashboard"), api<Provider[]>("/api/providers")]).then(([a, b]) => { setD(a); setP(b); }).catch(x => setE(x.message)); }, []);
  if (e) return <Err m={e} />; if (!d) return <p>Loading…</p>;
  return <div className="space-y-5">
    <Card><div className="grid grid-cols-2 gap-6 md:grid-cols-5">
      <Stat label="Projects" value={d.projects} /><Stat label="Completed videos" value={d.completed} /><Stat label="Active jobs" value={d.active_jobs} />
      <Stat label="Saved characters" value={d.characters} /><Stat label="Storage used" value={mb(d.storage_bytes)} /></div>
      <p className="mt-4 text-sm text-ink/70">API cost recorded so far: ${d.cost_actual.toFixed(2)} · Failed attempts: {d.failed_attempts}</p></Card>
    <div className="grid gap-5 md:grid-cols-2">
      <Card title="Provider status">{p.map(x => <div key={x.id} className="flex justify-between border-b border-line py-2 last:border-0 text-sm">
        <span>{x.name} <em className="not-italic text-ink/50">({x.kind}, {x.cost})</em></span>
        <span className={x.status === "connected" ? "text-ok font-semibold" : "text-fail"}>{x.status === "connected" ? "Connected" : "Needs setup"}</span></div>)}</Card>
      <Card title="Recent projects">{d.recent_projects.length ? d.recent_projects.map(x => <div key={x.id} className="py-1 text-sm">{x.title} <span className="text-ink/50">— {x.status}</span></div>) : <p className="text-sm text-ink/70">No projects yet. Create one in Projects.</p>}</Card>
      <Card title="Recent errors">{d.recent_errors.length ? d.recent_errors.map(x => <div key={x.id} className="py-1 text-sm text-fail">{x.agent}: {x.message}</div>) : <p className="text-sm text-ink/70">No errors recorded.</p>}</Card>
    </div></div>;
}

function Projects() {
  const [list, setList] = useState<Project[]>([]); const [t, setT] = useState(""); const [desc, setDesc] = useState(""); const [mode, setMode] = useState("local"); const [e, setE] = useState("");
  const load = useCallback(() => api<Project[]>("/api/projects").then(setList).catch(x => setE(x.message)), []);
  useEffect(() => { load(); }, [load]);
  const add = async () => { setE(""); try { await api("/api/projects", { method: "POST", body: JSON.stringify({ title: t, description: desc, mode }) }); setT(""); setDesc(""); load(); } catch (x) { setE((x as Error).message); } };
  const del = async (id: string) => { if (confirm("Delete this project and its files?")) { await api(`/api/projects/${id}`, { method: "DELETE" }); load(); } };
  return <div className="grid gap-5 md:grid-cols-[1fr_2fr]">
    <Card title="New project"><label className="block text-sm">Title<input className="mt-1 w-full rounded border border-line p-2" value={t} onChange={x => setT(x.target.value)} /></label>
      <label className="mt-3 block text-sm">Description<textarea className="mt-1 w-full rounded border border-line p-2" value={desc} onChange={x => setDesc(x.target.value)} /></label>
      <label className="mt-3 block text-sm">Generation mode<select className="mt-1 w-full rounded border border-line p-2" value={mode} onChange={x => setMode(x.target.value)}><option value="local">Local only (no cloud costs)</option><option value="cloud_assisted">Cloud-assisted (may cost money)</option></select></label>
      <button disabled={!t.trim()} onClick={add} className="mt-4 rounded bg-teal px-4 py-2 font-semibold text-white disabled:opacity-40">Create project</button><Err m={e} /></Card>
    <Card title="All projects">{list.length === 0 && <p className="text-sm text-ink/70">Nothing here yet. Name your first project to begin.</p>}
      {list.map(p => <div key={p.id} className="flex items-center justify-between border-b border-line py-2 last:border-0"><div><div className="font-semibold">{p.title}</div><div className="text-xs text-ink/60">{p.status} · {p.mode === "local" ? "local only" : "cloud-assisted"}</div></div>
        <button onClick={() => del(p.id)} className="text-sm text-fail underline">Delete</button></div>)}</Card></div>;
}

function Characters() {
  const [list, setList] = useState<Character[]>([]); const [name, setName] = useState(""); const [pers, setPers] = useState(""); const [e, setE] = useState("");
  const load = useCallback(() => api<Character[]>("/api/characters").then(setList).catch(x => setE(x.message)), []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>) => { setE(""); try { await f(); load(); } catch (x) { setE((x as Error).message); } };
  const upload = (id: string, f: File | undefined) => { if (!f) return; const fd = new FormData(); fd.append("file", f); run(() => api(`/api/characters/${id}/references?angle=front`, { method: "POST", body: fd })); };
  return <div className="grid gap-5 md:grid-cols-[1fr_2fr]">
    <Card title="New character"><label className="block text-sm">Name<input className="mt-1 w-full rounded border border-line p-2" value={name} onChange={x => setName(x.target.value)} /></label>
      <label className="mt-3 block text-sm">Personality<textarea className="mt-1 w-full rounded border border-line p-2" value={pers} onChange={x => setPers(x.target.value)} /></label>
      <button disabled={!name.trim()} onClick={() => run(async () => { await api("/api/characters", { method: "POST", body: JSON.stringify({ name, personality: pers }) }); setName(""); setPers(""); })} className="mt-4 rounded bg-teal px-4 py-2 font-semibold text-white disabled:opacity-40">Save draft</button>
      <p className="mt-3 text-xs text-ink/60">Full appearance profile and image-based creation arrive in Phase 3. Today you can store identity, upload references and lock it.</p><Err m={e} /></Card>
    <Card title="Character library">{list.length === 0 && <p className="text-sm text-ink/70">No characters yet. Create up to three main characters.</p>}
      {list.map(c => <div key={c.id} className="border-b border-line py-3 last:border-0"><div className="flex justify-between"><span className="font-semibold">{c.name} <span className="text-xs font-normal text-ink/60">v{c.version}</span></span>
        <span className={c.status === "approved" ? "text-ok text-sm font-semibold" : "text-sm text-signal"}>{c.status === "approved" ? "Locked identity" : "Draft"}</span></div>
        <div className="text-xs text-ink/60">{c.reference_count} reference image(s) · {c.has_voice ? "voice assigned" : "no voice yet"}</div>
        {c.status !== "approved" && <div className="mt-2 flex gap-3 text-sm"><label className="cursor-pointer underline">Add reference image<input type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" onChange={x => upload(c.id, x.target.files?.[0])} /></label>
          <button className="underline" onClick={() => run(() => api(`/api/characters/${c.id}/approve`, { method: "POST" }))}>Approve and lock</button></div>}</div>)}</Card></div>;
}

function Agents() {
  const [ev, setEv] = useState<Ev[]>([]);
  useEffect(() => { const f = () => api<Ev[]>("/api/agent-events").then(setEv).catch(() => {}); f(); const i = setInterval(f, 3000); return () => clearInterval(i); }, []);
  return <Card title="Agent activity (live from the job log)">{ev.length === 0 ? <p className="text-sm text-ink/70">No agent has run yet. Activity appears here as jobs are queued and processed.</p> :
    ev.map(x => <div key={x.id} className={`border-b border-line py-1 text-sm ${x.level === "error" ? "text-fail" : ""}`}><b>{x.agent}</b> · {x.message}</div>)}</Card>;
}

function Settings() {
  const [p, setP] = useState<Provider[]>([]); const [h, setH] = useState<any>(); const [tok, setTok] = useState(getToken());
  useEffect(() => { api<Provider[]>("/api/providers").then(setP).catch(() => {}); api("/api/hardware").then(setH).catch(() => {}); }, []);
  return <div className="space-y-5">
    <Card title="Access token"><p className="mb-2 text-sm">Paste the token from <code>storage/.api_token</code>. It stays in this browser only.</p>
      <input className="w-full rounded border border-line p-2 font-mono text-sm" value={tok} onChange={x => setTok(x.target.value)} />
      <button className="mt-2 rounded bg-teal px-4 py-2 font-semibold text-white" onClick={() => { setToken(tok); location.reload(); }}>Save token</button></Card>
    <Card title="Providers">{p.map(x => <div key={x.id} className="border-b border-line py-2 text-sm last:border-0"><div className="flex justify-between"><b>{x.name}</b><span>{x.kind} · {x.cost}</span></div>
      <div className={x.status === "connected" ? "text-ok" : "text-fail"}>{x.status === "connected" ? `Connected — ${x.detail}` : `Needs setup — ${x.help}`}</div></div>)}</Card>
    {h && <Card title="Your hardware"><p className="text-sm">{h.os} · {h.cpu_count} CPU threads · {h.disk_free_gb} GB free</p>
      <p className="mt-1 text-sm">{h.gpu.found ? `${h.gpu.name}, ${(h.gpu.vram_total_mb / 1024).toFixed(0)} GB VRAM` : h.gpu.note}</p>
      <ul className="mt-2 text-sm"><li>Text: {h.guidance.llm}</li><li>Images: {h.guidance.image}</li><li>Video: {h.guidance.video}</li></ul></Card>}</div>;
}

export default function App() {
  const [page, setPage] = useState("dashboard");
  const cur = NAV.find(n => n[0] === page)!;
  const views: Record<string, JSX.Element> = { dashboard: <Dashboard />, projects: <Projects />, characters: <Characters />, agents: <Agents />, settings: <Settings /> };
  return <div className="flex min-h-screen flex-col md:flex-row">
    <nav aria-label="Main" className="bg-ink p-4 text-paper md:w-60 md:shrink-0">
      <div className="mb-5 font-display text-xl font-bold">Nayan <span className="text-signal">Studio</span></div>
      <ul className="flex flex-wrap gap-1 md:block">{NAV.map(([id, label, ph]) => <li key={id}><button onClick={() => setPage(id)} aria-current={page === id}
        className={`w-full rounded px-3 py-2 text-left text-sm ${page === id ? "bg-teal" : "hover:bg-white/10"}`}>{label}{ph > PHASE_DONE && <span className="ml-1 text-xs text-paper/50">Phase {ph}</span>}</button></li>)}</ul></nav>
    <main className="flex-1 p-5 md:p-8"><h1 className="mb-5 font-display text-3xl font-bold">{cur[1]}</h1>
      {views[page] ?? <Card><p>This section is built in Phase {cur[2]}. It is not available yet, and nothing here is simulated.</p></Card>}</main></div>;
}
