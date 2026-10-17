import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark" | "system";

// Saved per browser. index.html reads the same key before the app loads, so the
// right colors are there on the first paint.
const KEY = "strata-theme";
const DEFAULT: Theme = "system";
const media = window.matchMedia("(prefers-color-scheme: dark)");
const listeners = new Set<() => void>();

function read(): Theme {
  try {
    const v = localStorage.getItem(KEY);
    return v === "light" || v === "dark" || v === "system" ? v : DEFAULT;
  } catch {
    return DEFAULT;
  }
}

let current = read();

function apply() {
  const root = document.documentElement;
  const dark = current === "dark" || (current === "system" && media.matches);
  if (root.classList.contains("dark") === dark) return;
  // Switch every color at once instead of letting buttons fade one by one.
  root.classList.add("theme-switching");
  root.classList.toggle("dark", dark);
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("theme-switching")));
}

export function setTheme(theme: Theme) {
  current = theme;
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    /* private mode: the choice lasts until the tab closes */
  }
  apply();
  listeners.forEach((l) => l());
}

/** Keep following the browser when the theme is "system" and the OS switches. */
export function watchSystemTheme() {
  apply();
  media.addEventListener("change", apply);
}

export function useTheme(): Theme {
  return useSyncExternalStore(
    (l) => (listeners.add(l), () => listeners.delete(l)),
    () => current,
  );
}
