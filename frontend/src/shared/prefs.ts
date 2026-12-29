// What the browser remembers of how the author likes the pages.
type Pref = "filter" | "original" | "split" | "split-v" | "zoom" | "drawn";

export function recall(pref: Pref): string {
  try {
    return localStorage.getItem(`stet-${pref}`) ?? "";
  } catch {
    return ""; // storage can be switched off
  }
}

export function remember(pref: Pref, value: string | number): void {
  try {
    localStorage.setItem(`stet-${pref}`, String(value));
  } catch {
    // the choice holds for this visit
  }
}
