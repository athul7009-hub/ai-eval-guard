const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "" : "http://localhost:8000");

export const DEMO_MODE =
  import.meta.env.DEV || import.meta.env.VITE_DEMO_MODE === "true";

export const DEMO_KEYS: Record<"admin" | "evaluator" | "viewer", string> = DEMO_MODE
  ? {
      admin: "eg_admin_demo_key_2026",
      evaluator: "eg_evaluator_demo_key_2026",
      viewer: "eg_viewer_demo_key_2026",
    }
  : { admin: "", evaluator: "", viewer: "" };

let currentApiKey = DEMO_MODE
  ? DEMO_KEYS.admin
  : localStorage.getItem("evalguard_api_key") || "";

export function setApiKey(key: string) {
  currentApiKey = key;
  if (!DEMO_MODE && key) {
    localStorage.setItem("evalguard_api_key", key);
  }
}

export function getApiKey(): string {
  return currentApiKey;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "X-API-Key": currentApiKey,
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const json = await resp.json();
      detail = json.detail || JSON.stringify(json);
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  if (resp.status === 204) return undefined as T;
  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await resp.json()) as T;
  }
  return (await resp.text()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body !== undefined ? JSON.stringify(body) : undefined }),
  del: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  baseUrl: API_BASE,
};
