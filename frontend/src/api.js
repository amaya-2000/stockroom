// The ONLY file that talks to the backend.
// Tokens are kept in localStorage, so you stay logged in after a page reload.

async function send(path, method, body) {
  const headers = { "Content-Type": "application/json" };
  const token = localStorage.getItem("access");
  // signup, login and refresh are public; everything else needs the token
  const isPublic = path.startsWith("/auth/") && path !== "/auth/me/";
  if (token && !isPublic) headers.Authorization = `Bearer ${token}`;

  return fetch("/api/v1" + path, { method, headers, body: body && JSON.stringify(body) });
}

// Get a new access token using the refresh token. Returns true if it worked.
async function refreshAccessToken() {
  const refresh = localStorage.getItem("refresh");
  if (!refresh) return false;
  const response = await send("/auth/refresh/", "POST", { refresh });
  if (!response.ok) return false;
  localStorage.setItem("access", (await response.json()).access);
  return true;
}

export function saveTokens(tokens) {
  localStorage.setItem("access", tokens.access);
  localStorage.setItem("refresh", tokens.refresh);
}

export function logout() {
  localStorage.clear();
  window.location.assign("/login");
}

export async function api(path, method = "GET", body) {
  let response = await send(path, method, body);

  // 401 = access token expired. Refresh it and try once more.
  if (response.status === 401 && !path.startsWith("/auth/login")) {
    if (await refreshAccessToken()) response = await send(path, method, body);
    else if (localStorage.getItem("access")) logout();
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new Error(data?.error?.message || "Something went wrong.");
  return data;
}
