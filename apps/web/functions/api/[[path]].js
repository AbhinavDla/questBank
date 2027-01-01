// Cloudflare Pages runs this for every /api/... request and passes it on to the
// API. The browser only ever sees one site, so the login cookie stays
// SameSite=Lax and no CORS is needed. API_ORIGIN is set per environment.
export function onRequest({ request, env }) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api/, "");
  return fetch(new Request(env.API_ORIGIN + path + url.search, request));
}
