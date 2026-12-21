export async function api(path, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-SDLC": "1" },
    body: JSON.stringify(body),
  };
  const response = await fetch(`/api/projects${path}`, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : null;
    throw new Error(detail ?? "Check what you entered and try again.");
  }
  return data;
}
