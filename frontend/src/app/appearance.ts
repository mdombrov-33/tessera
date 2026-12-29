import { create } from "zustand";
export const choices = {
  theme: ["Graphite", "Paper", "Obsidian", "Industrial", "System"],
  accent: ["Default", "Lime", "Blue", "Amber"],
  density: ["Compact", "Balanced", "Roomy"],
  motion: ["System", "Reduced"],
};
const defaults = {
  theme: "Graphite",
  accent: "Default",
  density: "Balanced",
  motion: "System",
};
type Appearance = typeof defaults;
const key = "tessera.appearance.v1";
function read() {
  const values = { ...defaults };
  try {
    const stored = JSON.parse(localStorage.getItem(key) ?? "{}");
    for (const name of Object.keys(choices) as (keyof Appearance)[]) {
      if (choices[name].includes(stored[name])) values[name] = stored[name];
    }
  } catch {
    /* Private browsing or invalid preferences. */
  }
  return values;
}
export const useAppearance = create<Appearance>(() => read());
function apply(values: Appearance) {
  Object.assign(document.documentElement.dataset, values, {
    theme:
      values.theme === "System"
        ? window.matchMedia?.("(prefers-color-scheme: light)").matches
          ? "Paper"
          : "Graphite"
        : values.theme,
  });
}
apply(useAppearance.getState());
window
  .matchMedia?.("(prefers-color-scheme: light)")
  .addEventListener("change", () => apply(useAppearance.getState()));
useAppearance.subscribe((values) => {
  apply(values);
  try {
    localStorage.setItem(key, JSON.stringify(values));
  } catch {
    /* Session only. */
  }
});
export function resetAppearance() {
  useAppearance.setState(defaults);
}
