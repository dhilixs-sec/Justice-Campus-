/* API client with HttpOnly cookie auth, CSRF header, error normalization, and WebSocket hub */
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest(path, options = {}) {
  const headers = {
    "X-Requested-With": "JusticeCampus",
    ...(options.headers || {}),
  };
  const init = {
    credentials: "same-origin",
    ...options,
    headers,
  };
  if (options.body && typeof options.body === "object" && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }

  const res = await fetch(path, init);
  const contentType = res.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) {
    data = await res.json();
  } else {
    data = await res.text();
  }

  if (!res.ok) {
    let msg = "Request failed. Please try again.";
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") msg = data.detail;
      else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        msg = data.detail[0].msg.replace(/^Value error,\s*/i, "");
      }
    }
    throw new ApiError(msg, res.status);
  }
  return data;
}

export const api = {
  get: (p) => apiRequest(p, { method: "GET" }),
  post: (p, body) => apiRequest(p, { method: "POST", body }),
  patch: (p, body) => apiRequest(p, { method: "PATCH", body }),
  del: (p) => apiRequest(p, { method: "DELETE" }),
};

let ws = null;
let pingTimer = null;

export function connectNotificationSocket({ onMessage, onStatus }) {
  disconnectNotificationSocket();
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  try {
    ws = new WebSocket(`${proto}//${location.host}/ws/notifications`);
  } catch {
    onStatus?.(false);
    return;
  }

  ws.onopen = () => {
    onStatus?.(true);
    pingTimer = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 25000);
  };

  ws.onmessage = (evt) => {
    try {
      const payload = JSON.parse(evt.data);
      if (payload.event === "notification") onMessage?.(payload.data);
    } catch {
      /* ignore malformed frames */
    }
  };

  ws.onclose = () => {
    onStatus?.(false);
    if (pingTimer) clearInterval(pingTimer);
    pingTimer = null;
  };
  ws.onerror = () => onStatus?.(false);
}

export function disconnectNotificationSocket() {
  if (pingTimer) clearInterval(pingTimer);
  pingTimer = null;
  if (ws) {
    try { ws.close(); } catch { /* noop */ }
    ws = null;
  }
}
