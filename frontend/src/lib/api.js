// Thin client for the FastAPI backend.

export async function uploadAudio(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/analyze", { method: "POST", body: form });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Upload failed (${res.status}): ${detail}`);
  }
  const { job_id } = await res.json();
  return job_id;
}

export function streamUrl(jobId) {
  return `/api/stream/${jobId}`;
}
