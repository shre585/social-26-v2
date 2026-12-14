const RAW_BASE = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
export const BASE_URL = RAW_BASE;

export function resolveApiUrl(path) {
  if (!path) return '';
  if (/^https?:\/\//i.test(path)) return path;
  const clean = path.startsWith('/') ? path : `/${path}`;
  return RAW_BASE ? `${RAW_BASE}${clean}` : clean;
}

async function requestJson(path, options = {}) {
  const url = resolveApiUrl(path);
  let res;
  try {
    res = await fetch(url, {
      ...options,
      headers: {
        ...(options.body && !(options.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        ...(options.headers || {}),
      },
    });
  } catch (err) {
    throw new Error('Cannot reach backend server. If hosted on free tier, it may be waking up—please wait a few seconds and retry.');
  }

  let data = null;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    const detail = data?.detail || data?.message || `HTTP ${res.status} error`;
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
    err.status = res.status;
    throw err;
  }
  return data;
}

export async function wakeUpBackend() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    await fetch(resolveApiUrl('/api/health'), { signal: controller.signal });
  } catch {
    // Non-fatal wake-up ping
  } finally {
    clearTimeout(timer);
  }
}

export const getHealth = () => requestJson('/api/health');
export const getPlatforms = () => requestJson('/api/platforms');
export const getJobs = () => requestJson('/api/jobs');
export const getStatus = (jobId) => requestJson(`/api/status/${jobId}`);
export const getResults = (jobId) => requestJson(`/api/results/${jobId}`);
export const deleteJob = (jobId) => requestJson(`/api/results/${jobId}`, { method: 'DELETE' });

export async function uploadFile(file, onProgress) {
  await wakeUpBackend();
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', resolveApiUrl('/api/upload'), true);
    xhr.timeout = 180000;

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && typeof onProgress === 'function') {
        onProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    };

    xhr.onload = () => {
      try {
        const parsed = JSON.parse(xhr.responseText || '{}');
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(parsed);
        } else {
          reject(new Error(parsed.detail || `Upload failed (${xhr.status})`));
        }
      } catch {
        reject(new Error(`Upload failed with status ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error('Upload connection reset or blocked. Check CORS / backend health and retry.'));
    xhr.ontimeout = () => reject(new Error('Upload timed out after 3 minutes.'));

    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}

export async function uploadUrl(url) {
  await wakeUpBackend();
  return requestJson('/api/upload-url', {
    method: 'POST',
    body: JSON.stringify({ url }),
  });
}

export const startProcessing = (payload) =>
  requestJson('/api/process', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const updateClipContent = (jobId, clipId, platformId, payload) =>
  requestJson(`/api/results/${jobId}/clips/${clipId}/${platformId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });

export const previewSpeed = (payload) =>
  requestJson('/api/speed/preview', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const applySpeed = (payload) =>
  requestJson('/api/speed/apply', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const regenerateClips = (payload) =>
  requestJson('/api/clips/regenerate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const retryAnalysis = (payload) =>
  requestJson('/api/analyze/retry', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const getAiStatus = (verify = false) =>
  requestJson(`/api/ai/status?verify=${verify ? 'true' : 'false'}`);

export const getDownloadAllUrl = (jobId) => resolveApiUrl(`/api/download-all/${jobId}`);
