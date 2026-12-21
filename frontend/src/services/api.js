const BASE = "";
const listeners = new Map();

export function onUnauthorized(token, handler) {
  listeners.set(token, handler);
  return () => listeners.delete(token);
}

export async function api(path, { method = "GET", token, body, form, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(`${BASE}${path}`, { method, headers, signal, body: payload });
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (res.status === 401 && token) listeners.get(token)?.();
  if (!res.ok) {
    const detail = data?.detail;
    const msg = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join("; ") : res.statusText;
    throw new Error(msg || "Request failed");
  }
  return data;
}

export function queueOffline(item) {
  const key = "sahai.offlineQueue";
  const q = JSON.parse(localStorage.getItem(key) || "[]");
  q.push(item);
  localStorage.setItem(key, JSON.stringify(q));
}

export function readQueue() {
  return JSON.parse(localStorage.getItem("sahai.offlineQueue") || "[]");
}

export function clearQueue() {
  localStorage.removeItem("sahai.offlineQueue");
}
