import { projectApi } from "../../shared/api";
import { switchLanguage } from "../../shared/i18n";
import { kept } from "../../shared/same";
import { Browsing } from "./browsing";
import { DocumentData } from "./document";
import { Drafts } from "./drafts";
import { type Handing, handing, type ReplyState } from "./model";
import { Notices } from "./notices";
import { Replies } from "./replies";
import { Store } from "./store";

/** The state of the review page of one document, and everything the author can do to it. */
export function createReview(slug: string) {
  const store = new Store();
  const api = projectApi(slug);
  const notices = new Notices(store);
  const drafts = new Drafts(store, api);
  const document = new DocumentData(store, api, drafts, notices);
  const browsing = new Browsing(store, document, slug);
  const replies = new Replies(store, api, document, drafts, browsing, notices);

  /** Load the document and follow it until the function returned is called. */
  const watch = () => {
    const close = () => {
      drafts.handOver();
      browsing.keepPlace();
    };
    const end = document.watch(() => browsing.resume());
    addEventListener("pagehide", close);
    return () => {
      end();
      removeEventListener("pagehide", close);
    };
  };
  const type = (n: number, text: string) => {
    browsing.type(n);
    document.write(n, text);
    drafts.type(n, text);
  };

  /** The page is loaded again in the other language: no draft may be left to store. */
  const language = async (chosen: string) => {
    await drafts.stored();
    await switchLanguage(chosen);
  };
  let reply: ReplyState = { writing: false, saved: null, offline: false, busy: false, sending: null, refused: "" };

  return {
    subscribe: store.subscribe,
    snapshot: store.snapshot,
    screens: store.screens,
    watch,
    issue: document.issue,
    get browsed() {
      return browsing.browsed;
    },
    /** Null until it is known. */
    get handing(): Handing | null {
      const { view, handover } = store.state;
      return view && handover && handing(handover, view.issues);
    },
    /** The same object as long as nothing in it changes. */
    get reply() {
      const { focus, writing, saved, trouble, sending, refused } = store.state;
      const own = <T extends { n: number }>(what: T | null) => (what?.n === focus ? what : null);
      reply = kept(reply, {
        writing: writing === focus,
        saved: own(saved)?.ok ?? null,
        offline: trouble !== null,
        busy: own(sending) !== null,
        sending: own(sending)?.verdict ?? null,
        refused: own(refused)?.why ?? "",
      });
      return reply;
    },
    /** These stay the same for the life of the page. */
    actions: {
      build: document.build,
      goLive: document.goLive,
      handOver: document.handOver,
      loadDiff: document.diff,
      diffFailed: (error: unknown) => notices.failed("review.diff.failed", error),
      type,
      store: drafts.stored,
      send: replies.send,
      undo: replies.undo,
      remove: replies.remove,
      note: replies.note,
      knowDrawing: replies.knowDrawing,
      busy: replies.busy,
      focus: browsing.focus,
      step: browsing.step,
      first: browsing.first,
      leave: browsing.leave,
      hover: browsing.hover,
      unfold: browsing.unfold,
      isUnfolded: browsing.isUnfolded,
      write: browsing.write,
      enter: browsing.enter,
      pickFilter: browsing.pickFilter,
      search: browsing.search,
      find: browsing.find,
      zoom: browsing.zoom,
      showMark: browsing.showMark,
      pickMark: browsing.pickMark,
      switchLanguage: language,
      openUnfiled: browsing.openUnfiled,
      dismiss: notices.dismiss,
    },
  };
}
