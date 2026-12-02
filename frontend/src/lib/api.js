export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function api(path, { method = 'GET', body, token, raw = false } = {}) {
  const headers = {};
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    const payload = body === undefined ? undefined : isForm ? body : JSON.stringify(body);
    res = await fetch(`/api${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, 'network', 'Cannot reach the Wesal server. Is the backend running?');
  }
  if (!res.ok) {
    let data = {};
    try { data = await res.json(); } catch { /* non-JSON error */ }
    throw new ApiError(res.status, data.error || 'http_error', data.message || `Request failed (${res.status})`);
  }
  return raw ? res : res.json();
}
