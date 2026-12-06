const BASE = "http://127.0.0.1:8000";
export const getToken = () => localStorage.getItem("nayan_token") ?? "";
export const setToken = (t: string) => localStorage.setItem("nayan_token", t.trim());
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(BASE + path, { ...init, headers: { Authorization: `Bearer ${getToken()}`, ...(init.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : {}), ...init.headers } });
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail ?? m; } catch {} throw new Error(typeof m === "string" ? m : JSON.stringify(m)); }
  return r.status === 204 ? (undefined as T) : r.json();
}
export interface Project { id: string; title: string; description: string; status: string; mode: string; updated_at: string }
export interface Character { id: string; name: string; status: string; version: number; reference_count: number; has_voice: boolean; personality: string }
export interface Provider { id: string; name: string; kind: string; cost: string; status: string; detail?: string; help?: string }
export interface Dash { projects: number; completed: number; active_jobs: number; characters: number; failed_attempts: number; cost_actual: number; storage_bytes: number; recent_projects: Project[]; recent_errors: { id: string; agent: string; message: string }[] }
export interface Ev { id: string; agent: string; level: string; message: string; created_at: string }
