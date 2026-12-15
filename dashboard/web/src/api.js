// Tiny wrapper around the Flask API. Every call throws an Error with the server's message on failure.
async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(body.error || `Request failed (${res.status})`);
    err.problems = body.problems;
    throw err;
  }
  return body;
}

export const api = {
  listScripts: () => request("/scripts"),
  addScripts: (scripts) => request("/scripts", { method: "POST", body: JSON.stringify(scripts) }),
  render: (id) => request(`/scripts/${id}/render`, { method: "POST" }),
  renderStatus: () => request("/render"),
  metadata: (id) => request(`/scripts/${id}/metadata`),
  publish: (id) => request(`/scripts/${id}/published`, { method: "POST" }),
  batch: () => request("/batch"),
  startBatch: (format, ids) => request("/batch", { method: "POST", body: JSON.stringify(ids ? { format, ids } : { format }) }),
  stopBatch: () => request("/batch/stop", { method: "POST" }),
  retryBatch: () => request("/batch/retry", { method: "POST" }),
  videoUrl: (id, version) => `/api/scripts/${id}/video?v=${version}`,
};
