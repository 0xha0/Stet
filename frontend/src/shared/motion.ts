/** The durations and the easing of styles/tokens.css, for animations that are made in code. */
export const TIME = { short: 180, long: 260, show: 400 };
export const OUT = "cubic-bezier(.16, 1, .3, 1)";
export const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const smooth = (): ScrollBehavior => (calm() ? "auto" : "smooth");
