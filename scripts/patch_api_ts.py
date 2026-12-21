"""Update frontend/src/services/api.ts to route all API calls through centralized apiFetch()."""

from __future__ import annotations

from pathlib import Path

path = Path("frontend/src/services/api.ts")
text = path.read_text(encoding="utf-8")

old_helpers = '''function withAuthHeaders(headers: HeadersInit = {}): HeadersInit {
  const token = getStoredAuthToken();
  if (!token) return headers;
  return { ...headers, Authorization: `Bearer ${token}` };
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody?.detail) detail = errBody.detail;
    } catch {
      // keep default HTTP status message
    }
    throw new Error(`Backend responded with ${detail}`);
  }
  return (await response.json()) as T;
}'''

new_helpers = '''export const AUTH_UNAUTHORIZED_EVENT = "safe-with-me:unauthorized";

function withAuthHeaders(headers: HeadersInit = {}): HeadersInit {
  const token = getStoredAuthToken();
  if (!token) return headers;
  return { ...headers, Authorization: `Bearer ${token}` };
}

async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const response = await fetch(input, {
    ...init,
    headers: withAuthHeaders(init.headers),
  });
  const isAuthEndpoint = input.includes("/auth/login") || input.includes("/auth/register");
  if (response.status === 401 && !isAuthEndpoint) {
    setStoredAuthToken(null);
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(AUTH_UNAUTHORIZED_EVENT));
    }
  }
  return response;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody?.detail) detail = errBody.detail;
    } catch {
      // keep default HTTP status message
    }
    if (response.status === 403) {
      throw new Error(`Access denied (HTTP 403): ${detail}`);
    }
    throw new Error(`Backend responded with ${detail}`);
  }
  return (await response.json()) as T;
}'''

assert old_helpers in text, "old_helpers block not found"
text = text.replace(old_helpers, new_helpers, 1)

# Replace every `await fetch(` outside apiFetch definition with `await apiFetch(`
marker = "async function apiFetch("
idx = text.index(marker)
end_idx = text.index("async function parseResponse<T>")
prefix = text[:end_idx]
suffix = text[end_idx:].replace("await fetch(", "await apiFetch(")
text = prefix + suffix

# Add fetchCurrentUser and authenticated dataset export helper at end
addition = '''

export interface AuthenticatedUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: string;
  role_label: string;
  is_active: boolean;
  is_approved: boolean;
  permissions: string[];
  last_login_at: string | null;
  created_at: string;
}

export async function fetchCurrentUser(): Promise<AuthenticatedUser> {
  const resp = await apiFetch(`${API_BASE_URL}/auth/me`);
  return parseResponse<AuthenticatedUser>(resp);
}

export async function downloadDatasetExport(
  datasetId: string,
  format: "json" | "csv",
  includeRecords = false
): Promise<void> {
  const url = getDatasetExportUrl(datasetId, format, includeRecords);
  const resp = await apiFetch(url);
  if (!resp.ok) {
    throw new Error(`Export failed (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = `dataset_${datasetId.slice(0, 8)}_report.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}
'''
if "fetchCurrentUser" not in text:
    text = text.rstrip() + addition

path.write_text(text, encoding="utf-8")
print("Updated api.ts successfully. Remaining raw fetch( calls:", text.count("await fetch("))
