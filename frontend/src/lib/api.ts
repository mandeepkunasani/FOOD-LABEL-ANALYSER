import axios, { AxiosError, type AxiosRequestConfig } from "axios";
import { useAuth } from "../store/auth";
import type { ChatMessage, Health, Meta, ScanDetail, ScanSummary, Stats, User } from "./types";

export const API_URL = ((import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000").replace(/\/$/, "");
export const api = axios.create({ baseURL: `${API_URL}/api`, withCredentials: true });

api.interceptors.request.use((c) => {
  const t = useAuth.getState().token;
  if (t) c.headers.Authorization = `Bearer ${t}`;
  return c;
});

let refreshing: Promise<string | null> | null = null;
export function refreshSession(): Promise<string | null> {
  refreshing ??= axios
    .post(`${API_URL}/api/auth/refresh`, null, { withCredentials: true })
    .then((r) => {
      useAuth.getState().set(r.data.user, r.data.access_token);
      return r.data.access_token as string;
    })
    .catch(() => {
      useAuth.getState().clear();
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

api.interceptors.response.use(
  (r) => r,
  async (e: AxiosError) => {
    const cfg = e.config as AxiosRequestConfig & { _retry?: boolean };
    if (e.response?.status === 401 && cfg && !cfg._retry && !cfg.url?.startsWith("/auth/")) {
      cfg._retry = true;
      const t = await refreshSession();
      if (t) return api({ ...cfg, headers: { ...cfg.headers, Authorization: `Bearer ${t}` } });
    }
    return Promise.reject(e);
  },
);

export function errorMessage(e: unknown, fallback = "Something went wrong"): string {
  if (axios.isAxiosError(e)) {
    const msg = (e.response?.data as { error?: { message?: string } })?.error?.message;
    if (msg) return msg;
    if (!e.response) return "Can't reach the server. Is the backend running?";
  }
  return e instanceof Error ? e.message : fallback;
}

type Session = { user: User; access_token: string };

export const authApi = {
  register: (d: { email: string; password: string; full_name: string }) => api.post<Session>("/auth/register", d).then((r) => r.data),
  login: (email: string, password: string) => api.post<Session>("/auth/login", { email, password }).then((r) => r.data),
  logout: () => api.post("/auth/logout"),
  changePassword: (current_password: string, new_password: string) => api.post("/auth/change-password", { current_password, new_password }),
};

export const meApi = {
  meta: () => api.get<Meta>("/meta").then((r) => r.data),
  update: (d: Partial<User>) => api.patch<User>("/me", d).then((r) => r.data),
  health: () => api.get<Health>("/me/health").then((r) => r.data),
  saveHealth: (d: Health) => api.put<Health>("/me/health", d).then((r) => r.data),
  remove: (password: string) => api.delete("/me", { data: { password } }),
};

export const scanApi = {
  create: (d: { image?: Blob; text?: string; product_name?: string }, onProgress?: (p: number) => void) => {
    const fd = new FormData();
    if (d.image) fd.append("image", d.image, "label.jpg");
    if (d.text) fd.append("text", d.text);
    if (d.product_name) fd.append("product_name", d.product_name);
    return api
      .post<ScanDetail>("/scans", fd, { timeout: 120_000, onUploadProgress: (e) => onProgress?.(e.total ? Math.round((e.loaded / e.total) * 100) : 0) })
      .then((r) => r.data);
  },
  list: (params: { q?: string; saved?: boolean; band?: string; sort?: string; limit?: number; offset?: number }) =>
    api.get<{ items: ScanSummary[]; total: number }>("/scans", { params }).then((r) => r.data),
  get: (id: string) => api.get<ScanDetail>(`/scans/${id}`).then((r) => r.data),
  update: (id: string, d: { product_name?: string; saved?: boolean }) => api.patch<ScanDetail>(`/scans/${id}`, d).then((r) => r.data),
  remove: (id: string) => api.delete(`/scans/${id}`),
  image: (id: string) => api.get<Blob>(`/scans/${id}/image`, { responseType: "blob" }).then((r) => r.data),
  chat: (id: string) => api.get<ChatMessage[]>(`/scans/${id}/chat`).then((r) => r.data),
  clearChat: (id: string) => api.delete(`/scans/${id}/chat`),
  stats: () => api.get<Stats>("/stats").then((r) => r.data),
};

/** Streams a chat reply (Server-Sent Events over fetch, so we can send the auth header). */
export async function streamChat(scanId: string, message: string, onDelta: (t: string) => void): Promise<string> {
  const send = (token: string | null) =>
    fetch(`${API_URL}/api/scans/${scanId}/chat`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify({ message }),
    });
  let res = await send(useAuth.getState().token);
  if (res.status === 401) res = await send(await refreshSession());
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => null);
    throw new Error(data?.error?.message ?? "Chat failed");
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let full = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const ev of events) {
      const name = /^event: (.*)$/m.exec(ev)?.[1];
      const raw = /^data: (.*)$/m.exec(ev)?.[1];
      if (!name || !raw) continue;
      const data = JSON.parse(raw);
      if (name === "delta") {
        full += data.text;
        onDelta(data.text);
      } else if (name === "error") throw new Error(data.message);
    }
  }
  return full;
}
