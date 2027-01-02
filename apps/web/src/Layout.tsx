import { Suspense } from "react";
import { NavLink, Outlet } from "react-router";
import { useMe } from "./auth/useMe";
import { useSendWaitingSets } from "./gym/useSendWaitingSets";
import { useAccountLook } from "./theme/useTheme";

const LINKS = [
  ["/today", "Today"],
  ["/quests", "Quests"],
  ["/money", "Money"],
  ["/progress", "Progress"],
  ["/profile", "Profile"],
];

/** The frame around every screen: content on top, navigation in thumb reach. */
export function Layout() {
  useAccountLook();
  useSendWaitingSets();
  const money = useMe().data?.money_stake_enabled ?? true;
  const links = LINKS.filter(([to]) => money || to !== "/money");
  return (
    <>
      <main className="mx-auto max-w-xl px-4 pt-6 pb-28">
        <Suspense fallback={<p role="status">Loading…</p>}>
          <Outlet />
        </Suspense>
      </main>
      <nav className="border-line bg-card fixed inset-x-0 bottom-0 border-t pb-[env(safe-area-inset-bottom)]">
        <ul className="mx-auto flex max-w-xl">
          {links.map(([to, name]) => (
            <li key={to} className="flex-1">
              <NavLink
                to={to}
                className={({ isActive }) =>
                  `grid min-h-14 place-items-center text-sm no-underline ${
                    isActive ? "font-semibold" : "text-muted"
                  }`
                }
              >
                {name}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </>
  );
}
