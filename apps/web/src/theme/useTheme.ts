import { useEffect } from "react";
import { useMe } from "../auth/useMe";

export const THEMES = [
  { id: "default", name: "Default" },
  { id: "midnight", name: "Midnight" },
  { id: "forest", name: "Forest" },
  { id: "sunset", name: "Sunset" },
  { id: "contrast", name: "High contrast" },
] as const;

export type Look = { theme: string; mode: string; density: string };

/** One attribute on <html>, and every colour on the page changes with it. */
export function applyLook(look: Look) {
  Object.assign(document.documentElement.dataset, look);
  localStorage.setItem("look", JSON.stringify(look)); // for theme.js, next time
}

/** The account decides, so a choice on the laptop is there on the phone too. */
export function useAccountLook() {
  const me = useMe().data;
  const theme = me?.theme_preset;
  const mode = me?.theme_mode;
  const density = me?.density;
  useEffect(() => {
    if (theme && mode && density) applyLook({ theme, mode, density });
  }, [theme, mode, density]);
}
