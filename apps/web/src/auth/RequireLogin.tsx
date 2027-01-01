import { Navigate, Outlet, useLocation } from "react-router";
import { ApiError } from "../api/client";
import { useMe } from "./useMe";

export function RequireLogin() {
  const me = useMe();
  const { pathname, search } = useLocation();

  if (me.isPending) return <p role="status">Loading…</p>;
  if (me.error instanceof ApiError && me.error.status === 401) {
    const next = encodeURIComponent(pathname + search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  if (me.isError) {
    return (
      <p role="alert">
        Can't reach QuestBank. <button onClick={() => me.refetch()}>Retry</button>
      </p>
    );
  }
  return <Outlet />;
}

/** Only follow paths inside our own site: never "//evil.example". */
export function safeNext(raw: string | null): string {
  return raw && /^\/(?![/\\])/.test(raw) ? raw : "/today";
}
