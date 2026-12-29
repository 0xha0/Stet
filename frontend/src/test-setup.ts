import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import english from "../../src/stet/web/locales/en.json";

vi.stubGlobal("LANG", "en");
vi.stubGlobal("LANGUAGES", { en: "English", zh: "中文" });
vi.stubGlobal("STRINGS", english);
// parts of a browser that jsdom has not
vi.stubGlobal("matchMedia", (query: string) => ({
  matches: false,
  media: query,
  addEventListener() {},
  removeEventListener() {},
}));
class Observer {
  observe() {}
  unobserve() {}
  disconnect() {}
}
if (!("ResizeObserver" in globalThis)) vi.stubGlobal("ResizeObserver", Observer);
if (!("IntersectionObserver" in globalThis)) vi.stubGlobal("IntersectionObserver", Observer);
Element.prototype.scrollTo = function scrollTo() {} as Element["scrollTo"];
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
Element.prototype.getAnimations = () => [];
Element.prototype.animate = () => ({ finished: Promise.resolve(), cancel() {} }) as unknown as Animation;

afterEach(cleanup);
