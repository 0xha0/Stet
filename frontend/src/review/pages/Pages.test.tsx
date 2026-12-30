import { act, fireEvent, render, screen } from "@testing-library/react";
import { createRef } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { TIME } from "../../shared/motion";
import type { MarkRect } from "../../shared/types";
import { issue as anIssue, view as aView } from "../fake-service";
import type { ViewerScreen } from "../state/screen";
import type { ViewerProps } from "../viewer";
import { Pages } from "./Pages";

const rect = (p: number, y: number, k: MarkRect["k"] = "added"): MarkRect => ({
  p,
  x: 0.1,
  y,
  w: 0.5,
  h: 0.02,
  k,
  lo: 0.1,
  hi: 0.9,
});
const issue: typeof anIssue = (n, over) => anIssue(n, { rects: [], badges: [], ...over });
const issues = [
  issue(1, { rects: [rect(1, 0.1), rect(1, 0.2), rect(2, 0.1)], badges: [{ p: 1, x: 0.05, y: 0.1 }] }),
  issue(2, { turn: "closed", page: 2, rects: [rect(2, 0.5, "removed")], badges: [{ p: 2, x: 0.05, y: 0.5 }] }),
];
const view = aView(issues, {
  page_w: 600,
  page_h: 800,
  pages: ["p-1.png", "p-2.png"],
  photos: [{ p: 2, x: 0.1, y: 0.2, w: 0.5, h: 0.25 }],
  unassigned: [
    {
      key: "main.tex:9:0",
      file: "main.tex",
      line: 9,
      macro: "new",
      label: "",
      role: "added",
      text: "loose",
      page: 1,
      rects: [rect(1, 0.8)],
    },
  ],
});

function open(over: Partial<ViewerProps> = {}, loaded = true) {
  const props: ViewerProps = {
    slug: "a b",
    view,
    focus: null,
    hot: null,
    news: new Set(),
    filter: "all",
    original: false,
    onHover: vi.fn(),
    onPick: vi.fn(),
    onPickMark: vi.fn(),
    onBox: vi.fn(async () => {}),
    ref: createRef<ViewerScreen>(),
    ...over,
  };
  const { container, rerender, unmount } = render(<Pages {...props} />);
  if (loaded) for (const img of container.querySelectorAll(".page > img")) fireEvent.load(img);
  const all = (selector: string) => [...container.querySelectorAll<HTMLElement>(selector)];
  return {
    props,
    all,
    one: (selector: string) => all(selector)[0],
    update: (next: Partial<ViewerProps>) => rerender(<Pages {...props} {...next} />),
    unmount,
  };
}

beforeEach(() => {
  localStorage.clear();
  // every page is 600 by 800 pixels, at the top left of the window
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 600, 800));
});

describe("marks", () => {
  test("lie on their pages, with the number of their issue", () => {
    const { all, one } = open();
    expect(all(".page").map((page) => page.dataset.p)).toEqual(["1", "2"]);
    expect(all(".page > img").map((img) => img.getAttribute("src"))).toEqual([
      "/p/a%20b/pages/p-1.png?v=abc",
      "/p/a%20b/pages/p-2.png?v=abc",
    ]);
    expect(all('[data-p="1"] [data-marks] > *').map((mark) => mark.className)).toEqual([
      "rect added",
      "rect added",
      "number",
      "rect added loose",
    ]);
    expect(
      all('[data-p="2"] [data-marks] > *').map((mark) => [mark.className, mark.dataset.n, mark.textContent]),
    ).toEqual([
      ["rect added", "1", ""],
      ["rect removed settled", "2", ""],
      ["number", "2", "2"],
    ]);
    expect(one(".loose").dataset.mark).toBe("main.tex:9:0");
    expect(one('[data-p="1"] .rect').style).toMatchObject({ left: "10%", top: "10%", width: "50%", height: "2%" });
    expect(all(".photo")).toHaveLength(1);
    expect(one('[data-p="2"] > .photo img').style).toMatchObject({
      left: "-20%",
      top: "-80%",
      width: "200%",
      height: "400%",
    });
  });

  test("of issues outside the filter are dim, those of the open one stand out", () => {
    const { all, update } = open({ filter: "user" });
    const named = (name: string) => all(`.${name}`).map((mark) => `${mark.dataset.n} ${mark.classList[0]}`);
    expect(named("dim")).toEqual(["2 rect"]);
    update({ filter: "user", focus: 2 });
    expect(named("focus")).toEqual(["2 rect", "2 number"]);
    update({ filter: "closed", focus: null });
    expect(named("focus")).toEqual([]);
    expect(named("dim")).toEqual(["1 rect", "1 rect", "1 rect"]);
  });

  test("of a confirmed issue step back, whatever the filter shows", () => {
    const { all, update } = open({ filter: "user" });
    const settled = () => all(".settled").map((mark) => mark.dataset.n);
    expect(settled()).toEqual(["2"]);
    update({ filter: "closed" });
    expect(settled()).toEqual(["2"]);
  });
});

describe("a new view", () => {
  // Every render of a page asks for the message of its image, page.n.
  function pagesDrawn(run: () => void): number {
    const messages = vi.fn();
    const original = STRINGS;
    vi.stubGlobal(
      "STRINGS",
      new Proxy(original, {
        get: (all, key: string) => {
          if (key === "page.n") messages();
          return all[key];
        },
      }),
    );
    run();
    vi.stubGlobal("STRINGS", original);
    return messages.mock.calls.length;
  }

  test("draws only the pages whose marks changed, and keeps the elements", () => {
    const { all, update } = open();
    const images = all(".page > img");
    const badge = all(".number")[0];
    const changed = { ...view, issues: [view.issues[0], { ...view.issues[1], turn: "hold" as const }] };
    expect(pagesDrawn(() => update({ view: changed }))).toBe(1);
    expect(all(".number").map((mark) => mark.dataset.turn)).toEqual(["user", "hold"]);
    expect(all(".page > img")).toEqual(images);
    expect(all(".page > img")[0]).toBe(images[0]);
    expect(all(".number")[0]).toBe(badge);
  });

  test("draws nothing when only a thread changed", () => {
    const { update } = open();
    expect(
      pagesDrawn(() => update({ view: { ...view, issues: view.issues.map((was) => ({ ...was, draft: "typed" })) } })),
    ).toBe(0);
  });

  test("of another PDF loads its images", () => {
    const { all, update } = open();
    update({ view: { ...view, pdf_sha: "def" } });
    expect(all(".page > img").map((img) => img.getAttribute("src")?.split("?")[1])).toEqual(["v=def", "v=def"]);
  });

  test("focus draws only the pages the issue is on", () => {
    const { update } = open();
    expect(pagesDrawn(() => update({ focus: 2 }))).toBe(1);
  });
});

const MOUSE = { pointerId: 1, pointerType: "mouse", isPrimary: true };

describe("drawing", () => {
  const drag = (from: HTMLElement, ...points: [number, number][]) => {
    fireEvent.pointerDown(from, { ...MOUSE, clientX: 60, clientY: 80 });
    for (const [clientX, clientY] of points) fireEvent.pointerMove(window, { ...MOUSE, clientX, clientY });
  };

  test("sends the box in fractions of the page and shows it until it is there", async () => {
    let arrive = () => {};
    const onBox = vi.fn(
      () =>
        new Promise<void>((resolve) => {
          arrive = resolve;
        }),
    );
    const { all, one, props } = open({ onBox });
    drag(one('[data-p="2"] .rect'), [300, 400], [360, 240]);
    expect(one('[data-p="2"] > .draw').style).toMatchObject({ left: "10%", top: "10%", width: "50%" });
    fireEvent.pointerUp(window, MOUSE);
    expect(onBox).toHaveBeenCalledExactlyOnceWith({ p: 2, x: 0.1, y: 0.1, w: 0.5, h: expect.closeTo(0.2) });
    expect(props.onPick).not.toHaveBeenCalled();
    expect(one(".draw").className).toBe("draw sent");
    fireEvent.pointerMove(window, { ...MOUSE, clientX: 500, clientY: 500 });
    expect(one(".draw").style.width).toBe("50%");
    await act(async () => arrive());
    expect(all(".draw")).toEqual([]);
  });

  test("works in every direction and ends at the edge of the page", () => {
    const { one, props } = open();
    drag(one(".page"), [-50, -50]);
    fireEvent.pointerUp(window, MOUSE);
    expect(props.onBox).toHaveBeenCalledWith({ p: 1, x: 0, y: 0, w: 0.1, h: 0.1 });
  });

  test("a box that is too small counts for nothing", () => {
    const { all, one, props } = open();
    drag(one(".rect"), [67, 100]);
    expect(all(".draw")).toHaveLength(1);
    fireEvent.pointerUp(window, MOUSE);
    drag(one(".rect"), [100, 85]);
    fireEvent.pointerUp(window, MOUSE);
    expect(all(".draw")).toEqual([]);
    expect(props.onBox).not.toHaveBeenCalled();
    expect(props.onPick).not.toHaveBeenCalled();
  });

  test("Escape gives the box up and goes no further", () => {
    const { all, one, props } = open();
    const heard = vi.fn();
    document.addEventListener("keydown", heard);
    drag(one(".page"), [300, 400]);
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(all(".draw")).toEqual([]);
    fireEvent.pointerUp(window, MOUSE);
    expect(props.onBox).not.toHaveBeenCalled();
    expect(heard).not.toHaveBeenCalled();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(heard).toHaveBeenCalledOnce();
    document.removeEventListener("keydown", heard);
  });

  test("a press without a drag picks the issue or the loose mark, and nothing on bare paper", () => {
    const { one, props } = open();
    const press = (on: HTMLElement) => {
      drag(on, [62, 82]);
      fireEvent.pointerUp(window, MOUSE);
    };
    press(one('[data-p="2"] .number'));
    expect(props.onPick).toHaveBeenLastCalledWith(2);
    press(one(".rect"));
    expect(props.onPick).toHaveBeenLastCalledWith(1);
    press(one(".loose"));
    expect(props.onPickMark).toHaveBeenCalledExactlyOnceWith("main.tex:9:0");
    press(one("img"));
    fireEvent.pointerDown(one(".rect"), { ...MOUSE, button: 2 });
    fireEvent.pointerUp(window, MOUSE);
    expect(props.onPick).toHaveBeenCalledTimes(2);
    expect(props.onBox).not.toHaveBeenCalled();
  });

  test("takes the focus from a text field, calls the latest handler and ends with the page", () => {
    const field = document.body.appendChild(document.createElement("textarea"));
    const later = vi.fn();
    const { one, props, update, unmount } = open();
    update({ onPick: later });
    field.focus();
    drag(one(".rect"));
    expect(document.activeElement).toBe(document.body);
    fireEvent.pointerUp(window, MOUSE);
    expect(later).toHaveBeenCalledOnce();
    expect(props.onPick).not.toHaveBeenCalled();
    drag(one(".rect"));
    unmount();
    fireEvent.pointerUp(window, MOUSE);
    expect(later).toHaveBeenCalledOnce();
    field.remove();
  });
});

describe("the handle", () => {
  const animated = () => vi.spyOn(Element.prototype, "animate");
  const handle = (props: ViewerProps) => (props.ref as { current: ViewerScreen }).current;

  test("strokes the marks of an issue one after the other, later after a scroll", () => {
    const animate = animated();
    const { all, props } = open();
    handle(props).stroke(1, 0);
    expect(animate.mock.contexts).toEqual(all('.rect[data-n="1"]'));
    expect(animate.mock.calls.map(([, options]) => (options as KeyframeAnimationOptions).delay)).toEqual([0, 45, 90]);
    handle(props).stroke(2, 41);
    expect(animate).toHaveBeenLastCalledWith([{ backgroundSize: "0% 100%" }, { backgroundSize: "100% 100%" }], {
      duration: TIME.long,
      easing: "cubic-bezier(.16, 1, .3, 1)",
      delay: 260,
      fill: "backwards",
    });
  });

  test("under reduced motion marks fade in at once and numbers keep still", () => {
    const animate = animated();
    const { props } = open();
    vi.spyOn(globalThis, "matchMedia").mockReturnValue({ matches: true } as MediaQueryList);
    handle(props).stamp(1);
    expect(animate).not.toHaveBeenCalled();
    handle(props).stroke(2, 500);
    expect(animate).toHaveBeenCalledExactlyOnceWith(
      [{ opacity: 0, offset: 0 }],
      expect.objectContaining({ duration: TIME.long, delay: 0 }),
    );
  });

  test("stamps the numbers of an issue", () => {
    const animate = animated();
    const { one, props } = open();
    handle(props).stamp(2);
    expect(animate.mock.contexts).toEqual([one(".number[data-turn=closed]")]);
  });
});

describe("fingers", () => {
  const finger = (id: number, clientX: number, clientY: number) => ({
    pointerId: id,
    pointerType: "touch",
    isPrimary: id === 1,
    clientX,
    clientY,
  });
  const stroke = (on: Element, ...points: [number, number][]) => {
    fireEvent.pointerDown(on, finger(1, ...points[0]));
    for (const at of points.slice(1)) fireEvent.pointerMove(window, finger(1, ...at));
  };
  const lift = () => fireEvent.pointerUp(window, finger(1, 0, 0));
  const arm = () => fireEvent.click(screen.getByRole("button", { name: "Draw a box to comment" }));
  const armed = () => screen.getByRole("button", { name: "Draw a box to comment" }).getAttribute("aria-pressed");

  test("scroll and draw nothing until the author asks to draw", () => {
    const { all, one, props } = open();
    stroke(one("img"), [60, 80], [300, 400]);
    expect(all(".draw")).toEqual([]);
    lift();
    expect(props.onBox).not.toHaveBeenCalled();
    expect(props.onPick).not.toHaveBeenCalled();
  });

  test("tap the nearest mark in reach", () => {
    const { one, props } = open();
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function rect(this: Element) {
      const y = [...document.querySelectorAll('[data-p="1"] [data-marks] > *')].indexOf(this);
      return y < 0 ? new DOMRect(0, 0, 600, 800) : new DOMRect(100, 100 + y * 20, 200, 6);
    });
    const tap = (x: number, y: number) => {
      stroke(one("img"), [x, y]);
      lift();
    };
    tap(150, 172); // between the mark without an issue and the number, nearer to the mark
    expect(props.onPickMark).toHaveBeenCalledOnce();
    tap(150, 90);
    expect(props.onPick).toHaveBeenCalledExactlyOnceWith(1);
    tap(150, 80);
    tap(400, 110);
    expect(props.onPick).toHaveBeenCalledOnce();
  });

  test("draw one box once armed", () => {
    const { one, props } = open();
    arm();
    expect(one(".desk").hasAttribute("data-armed")).toBe(true);
    stroke(one("img"), [60, 80], [360, 240]);
    lift();
    expect(props.onBox).toHaveBeenCalledExactlyOnceWith({ p: 1, x: 0.1, y: 0.1, w: 0.5, h: expect.closeTo(0.2) });
    expect([armed(), one(".desk").hasAttribute("data-armed")]).toEqual(["false", false]);
  });

  test("set two corners by tapping", () => {
    const { all, one, props } = open();
    arm();
    stroke(one(".rect"), [360, 240], [364, 244]);
    lift();
    expect(all(".draw.corner")).toHaveLength(1);
    stroke(one("img"), [60, 80]);
    lift();
    expect(props.onBox).toHaveBeenCalledExactlyOnceWith({ p: 1, x: 0.1, y: 0.1, w: 0.5, h: expect.closeTo(0.2) });
    expect(props.onPick).not.toHaveBeenCalled();
    expect(all(".corner")).toEqual([]);
    expect(armed()).toBe("false");
  });

  test("a second finger gives the box up, a hand beside a pen does not", () => {
    const { all, one, props } = open();
    arm();
    stroke(one("img"), [60, 80], [360, 240]);
    fireEvent.pointerDown(one("img"), finger(2, 100, 100));
    expect(all(".draw")).toEqual([]);
    lift();
    expect(props.onBox).not.toHaveBeenCalled();
    expect(armed()).toBe("true");
    const pen = { pointerId: 5, pointerType: "pen", isPrimary: true };
    fireEvent.pointerDown(one("img"), { ...pen, clientX: 60, clientY: 80 });
    fireEvent.pointerDown(one("img"), finger(1, 500, 700));
    fireEvent.pointerMove(window, { ...pen, clientX: 360, clientY: 240 });
    fireEvent.pointerUp(window, pen);
    expect(props.onBox).toHaveBeenCalledOnce();
  });

  test("a press the browser takes over sends nothing", () => {
    const { all, one, props } = open();
    arm();
    stroke(one("img"), [60, 80], [360, 240]);
    fireEvent.pointerCancel(window, finger(1, 360, 240));
    expect(all(".draw")).toEqual([]);
    lift();
    expect(props.onBox).not.toHaveBeenCalled();
  });

  test("the button pressed again and Escape end drawing, with the corner that was set", () => {
    const { all, one } = open();
    const heard = vi.fn();
    document.addEventListener("keydown", heard);
    arm();
    stroke(one("img"), [60, 80]);
    lift();
    arm();
    expect([armed(), all(".draw").length]).toEqual(["false", 0]);
    arm();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect([armed(), heard.mock.calls.length]).toEqual(["false", 0]);
    document.removeEventListener("keydown", heard);
  });
});

describe("an image", () => {
  test("hides the marks of its page until it is there", () => {
    const { all, one } = open({}, false);
    const marks = () => all("[data-marks]").map((node) => node.hidden);
    expect(marks()).toEqual([true, true]);
    expect(all(".waiting")).toHaveLength(2);
    fireEvent.load(one("img"));
    expect(marks()).toEqual([false, true]);
    expect(all(".waiting")).toHaveLength(1);
  });

  test("that was complete before the page listened counts as loaded", () => {
    vi.spyOn(HTMLImageElement.prototype, "complete", "get").mockReturnValue(true);
    vi.spyOn(HTMLImageElement.prototype, "naturalWidth", "get").mockReturnValue(1275);
    expect(
      open({}, false)
        .all("[data-marks]")
        .map((node) => node.hidden),
    ).toEqual([false, false]);
  });

  test("that fails is asked for without the sharper ones, then again by the author", () => {
    const { all, one, props } = open({}, false);
    expect(one("img").getAttribute("srcset")).toContain("&dpi=300");
    fireEvent.error(one("img"));
    expect(one("img").hasAttribute("srcset")).toBe(false);
    fireEvent.error(one("img"));
    expect(all('[data-p="1"] img')).toEqual([]);
    const again = screen.getByRole("button", { name: "Load again" });
    fireEvent.pointerDown(again, { ...MOUSE, clientX: 60, clientY: 80 });
    fireEvent.pointerMove(window, { ...MOUSE, clientX: 300, clientY: 400 });
    fireEvent.pointerUp(window, MOUSE);
    expect(props.onBox).not.toHaveBeenCalled();
    fireEvent.click(again);
    expect(screen.queryByText("This page could not be loaded.")).toBeNull();
    fireEvent.load(one('[data-p="1"] img'));
    expect(one("[data-marks]").hidden).toBe(false);
  });

  test("whose sharper version fails stays with its marks", () => {
    const { one } = open();
    fireEvent.error(one("img"));
    expect(one("[data-marks]").hidden).toBe(false);
    expect(one("img").getAttribute("src")).toContain("p-1.png");
  });
});

describe("the size of the pages", () => {
  // A browser's layout in short: a pane of 632 by 600 pixels, pages with a border of 16 pixels around and between them.
  const pane = { width: 632, height: 600 };
  let resized = () => {};
  const desk = () => document.querySelector<HTMLElement>(".desk")!;
  const wide = () => parseFloat(desk().style.getPropertyValue("--page")) || pane.width - 32;
  const handle = (props: ViewerProps) => (props.ref as { current: ViewerScreen }).current;
  const share = () => screen.getByTitle("Fit to width (0)");

  beforeEach(() => {
    vi.useFakeTimers();
    Object.assign(pane, { width: 632, height: 600 });
    vi.stubGlobal(
      "ResizeObserver",
      class {
        constructor(callback: () => void) {
          resized = callback;
        }
        observe() {}
        disconnect() {}
      },
    );
    vi.spyOn(Element.prototype, "clientWidth", "get").mockImplementation(() => pane.width);
    vi.spyOn(Element.prototype, "clientHeight", "get").mockImplementation(() => pane.height);
    vi.spyOn(Element.prototype, "scrollWidth", "get").mockImplementation(() => Math.max(pane.width, wide() + 32));
    vi.spyOn(Element.prototype, "scrollHeight", "get").mockImplementation(() => 2 * ((wide() * 4) / 3 + 16) + 72);
    vi.spyOn(Element.prototype, "scrollTo").mockImplementation(function scrollTo(
      this: Element,
      to?: ScrollToOptions | number,
    ) {
      const { left = 0, top = 0 } = to as ScrollToOptions;
      this.scrollLeft = Math.max(0, Math.min(left, this.scrollWidth - pane.width));
      this.scrollTop = Math.max(0, Math.min(top, this.scrollHeight - pane.height));
    });
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function rect(this: Element) {
      const page = this.closest<HTMLElement>(".page");
      if (!page) return new DOMRect(0, 0, pane.width, pane.height);
      const w = wide();
      const h = (w * 4) / 3;
      const x = Math.max(16, (pane.width - w) / 2) - desk().scrollLeft;
      const y = 16 + (Number(page.dataset.p) - 1) * (h + 16) - desk().scrollTop;
      const { left, top, width, height } = (this as HTMLElement).style;
      const part = (value: string) => parseFloat(value) / 100;
      return this === page
        ? new DOMRect(x, y, w, h)
        : new DOMRect(x + part(left) * w, y + part(top) * h, part(width) * w, part(height) * h);
    });
  });
  afterEach(() => vi.useRealTimers());

  const scroll = (top: number) => {
    desk().scrollTop = top;
    fireEvent.scroll(desk());
  };
  /** The point of a page at a place in the pane, in fractions of the page. */
  const at = (p: number, x: number, y: number) => {
    const box = document.querySelector(`[data-p="${p}"]`)!.getBoundingClientRect();
    return [(x - box.left) / box.width, (y - box.top) / box.height];
  };
  const near = ([x, y]: number[]) => [expect.closeTo(x), expect.closeTo(y)];
  const resize = (width: number, height = pane.height) => {
    Object.assign(pane, { width, height });
    act(() => resized());
  };

  test("fits the pane first; the buttons go by steps and the choice is remembered", () => {
    const { props, unmount } = open();
    expect([share().textContent, share().getAttribute("aria-pressed")]).toEqual(["75%", "true"]);
    fireEvent.click(screen.getByRole("button", { name: "Larger" }));
    expect([wide(), share().textContent, share().getAttribute("aria-pressed")]).toEqual([750, "94%", "false"]);
    act(() => handle(props).zoom(-1));
    expect(wide()).toBe(600);
    expect(localStorage.getItem("stet-zoom")).toBe("0.75");
    unmount();
    open();
    expect(share().getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(share());
    expect([share().getAttribute("aria-pressed"), localStorage.getItem("stet-zoom")]).toEqual(["true", ""]);
  });

  test("changes around the open issue's mark, or else around the middle", () => {
    const { props, update } = open();
    scroll(300);
    const middle = at(1, 316, 300);
    act(() => handle(props).zoom(1));
    expect(at(1, 316, 300)).toEqual(near(middle));
    act(() => handle(props).zoom(0));
    update({ focus: 2 });
    scroll(1000);
    const mark = document.querySelector(".rect.focus")!;
    const middleOf = () => {
      const box = mark.getBoundingClientRect();
      return [box.x + box.width / 2, box.y + box.height / 2];
    };
    const before = middleOf();
    act(() => handle(props).zoom(1));
    act(() => handle(props).zoom(1));
    expect(middleOf()).toEqual(near(before));
  });

  test("follows the wheel around the pointer and asks for sharper images once it rests", () => {
    open();
    scroll(300);
    const under = at(1, 200, 250);
    const sizes = () => document.querySelector("img")!.sizes;
    const pinched = () => fireEvent.wheel(desk(), { ctrlKey: true, deltaY: -20, clientX: 200, clientY: 250 });
    expect(pinched()).toBe(false); // the browser does not change the size of the whole page as well
    act(() => vi.advanceTimersByTime(20));
    pinched();
    pinched();
    act(() => vi.advanceTimersByTime(20));
    expect(wide()).toBeCloseTo(600 * Math.exp(0.6), 0);
    expect(at(1, 200, 250)).toEqual(near(under));
    expect([sizes(), share().textContent]).toEqual(["600px", "75%"]);
    act(() => vi.advanceTimersByTime(400));
    expect([sizes(), share().textContent]).toEqual(["1093px", "137%"]);
    expect(fireEvent.wheel(desk(), { deltaY: 20 })).toBe(true);
  });

  test("follows two fingers and holds the point between them", () => {
    open();
    scroll(300);
    const touches = (...points: [number, number][]) => ({
      targetTouches: points.map(([clientX, clientY]) => ({ clientX, clientY })),
    });
    const under = at(1, 300, 250);
    expect(fireEvent.touchStart(desk(), touches([250, 250]))).toBe(true);
    fireEvent.touchStart(desk(), touches([250, 250], [350, 250]));
    fireEvent.touchMove(desk(), touches([246, 250], [354, 250]));
    act(() => vi.advanceTimersByTime(20));
    fireEvent.touchMove(desk(), touches([232, 280], [448, 280]));
    act(() => vi.advanceTimersByTime(20));
    expect(wide()).toBeCloseTo(1200);
    expect(at(1, 340, 280)).toEqual(near(under));
    expect(share().textContent).toBe("75%");
    fireEvent.touchEnd(desk(), touches());
    expect(share().textContent).toBe("150%");
  });

  test("the text a third down the pane stays when the pane changes, and comes back with it", () => {
    open();
    scroll(400);
    const top = desk().scrollTop;
    const text = at(1, 0, 200)[1];
    resize(400, 300);
    fireEvent.scroll(desk());
    expect(at(1, 0, 100)[1]).toBeCloseTo(text);
    resize(632, 600);
    expect(desk().scrollTop).toBeCloseTo(top);
    resize(632, 400); // only lower: what is seen stays where it is
    expect(desk().scrollTop).toBeCloseTo(top);
  });

  test("the open issue's mark stays in view when the pane changes", () => {
    const { update } = open();
    update({ focus: 2 });
    scroll(1000);
    const y = () => document.querySelector(".rect.focus")!.getBoundingClientRect().y;
    expect(y()).toBeCloseTo(232);
    resize(400, 300);
    expect(y() / 300).toBeCloseTo(232 / 600, 1);
    resize(400, 100);
    expect(y()).toBeGreaterThan(0);
    expect(y()).toBeLessThan(100);
  });

  test("a scroll under way goes on to its aim when the pane changes", () => {
    const { props } = open();
    const scrollTo = vi.mocked(desk().scrollTo);
    handle(props).reveal(view.issues[1]);
    resize(560);
    expect(scrollTo).toHaveBeenLastCalledWith(expect.objectContaining({ behavior: "smooth" }));
    expect(document.querySelector('[data-p="2"] .removed')!.getBoundingClientRect().y).toBeCloseTo(200);
  });

  test("a rectangle is scrolled a third down the view, and sideways only if it is out of view", () => {
    const { props } = open();
    const scrollTo = vi.mocked(desk().scrollTo);
    const aim = view.issues[1].rects[0];
    expect(handle(props).reveal({ page: 2, rects: [aim] })).toBe(1032);
    expect(scrollTo).toHaveBeenLastCalledWith({ left: 0, top: 1032, behavior: "smooth" });
    expect(handle(props).reveal({ page: 2, rects: [aim] }, true)).toBe(0);
    expect(scrollTo).toHaveBeenLastCalledWith({ left: 0, top: 1032, behavior: "instant" });
    expect(handle(props).reveal({ page: 3, rects: [] })).toBe(0);
    for (let i = 0; i < 3; i++) act(() => handle(props).zoom(1));
    desk().scrollLeft = 500;
    handle(props).reveal({ page: 2, rects: [{ p: 2, x: 0.1, y: 0.5, w: 0.2, h: 0.02 }] }, true);
    expect(desk().scrollLeft).toBeLessThan(100);
    const left = desk().scrollLeft;
    handle(props).reveal({ page: 2, rects: [{ p: 2, x: 0.3, y: 0.6, w: 0.1, h: 0.02 }] }, true);
    expect(desk().scrollLeft).toBe(left);
  });

  test("the number of an issue comes into view with its rectangle", () => {
    const issue = { ...view.issues[1], badges: [{ p: 2, x: 0.05, y: 0.5 }], rects: [{ ...rect(2, 0.5), w: 0.2 }] };
    const { props } = open({ view: { ...view, issues: [view.issues[0], issue] } });
    for (let i = 0; i < 3; i++) act(() => handle(props).zoom(1));
    const left = () => {
      const page = document.querySelector('[data-p="2"]')!.getBoundingClientRect();
      return page.x + 0.05 * page.width;
    };
    desk().scrollLeft = 16 + 0.07 * wide(); // the rectangle is in view, its number is not
    expect(left()).toBeLessThan(0);
    handle(props).reveal(issue, true);
    expect(left()).toBeGreaterThanOrEqual(20);
  });

  test("the place in the pages can be kept and found again", () => {
    const { props } = open();
    scroll(512);
    const place = handle(props).place();
    scroll(0);
    handle(props).restore(place);
    expect(desk().scrollTop).toBeCloseTo(512);
  });
});
