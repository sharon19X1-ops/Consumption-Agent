// Thin API client. Same-origin in production; proxied to :8000 in dev.

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body && body.detail) detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json();
}

export function fetchReport({ start, end } = {}) {
  const params = new URLSearchParams();
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  const qs = params.toString();
  return getJSON(`/api/report${qs ? `?${qs}` : ""}`);
}

export function fetchProviders() {
  return getJSON("/api/providers");
}

export function fetchHealth() {
  return getJSON("/api/health");
}
