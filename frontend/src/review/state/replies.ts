import { type ProjectApi, Refused } from "../../shared/api";
import { remember } from "../../shared/prefs";
import type { Rect, Verdict } from "../../shared/types";
import type { Browsing } from "./browsing";
import type { DocumentData } from "./document";
import type { Drafts } from "./drafts";
import { following, unsent, visible } from "./model";
import type { Notices } from "./notices";
import type { Store } from "./store";

/** What the author does to the issues: replies, takes back, adds and deletes comments. */
export class Replies {
  private history: number[] = []; // issues replied to on this visit, latest last: what undo goes back through
  private running = 0;
  constructor(
    private store: Store,
    private api: ProjectApi,
    private document: DocumentData,
    private drafts: Drafts,
    private browsing: Browsing,
    private notices: Notices,
  ) {}

  /** Something is on its way to the service: a key pressed now is not meant for the issue that is open until then. */
  busy = () => this.running > 0;

  /** Do some work; `busy` says so until it is over. */
  private async keepBusy<T>(work: () => Promise<T>): Promise<T> {
    this.running++;
    try {
      return await work();
    } finally {
      this.running--;
    }
  }

  /** The same for work on the reply to an issue: its reply box takes no input meanwhile. */
  private async keepBusyWith<T>(n: number, verdict: Verdict | null, work: () => Promise<T>): Promise<T> {
    this.store.set({ sending: { n, verdict } });
    try {
      return await this.keepBusy(work);
    } finally {
      this.store.set({ sending: null });
    }
  }

  /** Send a reply with a verdict and go on to the next issue; after a comment on a drawn box, stay at its place on the
   * page. The text of one that could not be sent stays. Nothing is sent while the service cannot be reached. */
  send = async (n: number, verdict: Verdict): Promise<void> => {
    if (this.busy() || this.store.state.trouble !== null) return;
    this.browsing.refuse(null);
    const own = unsent(this.document.issue(n)!);
    const seen = this.document.seen(n);
    const refused = await this.keepBusyWith(n, verdict, async () => {
      try {
        await this.drafts.hold();
        await this.api.post(n, this.document.issue(n)?.draft ?? "", verdict, seen);
      } catch (error) {
        return { n, why: (error as Error).message };
      }
      await this.goOn(n, verdict, own);
      return null;
    });
    if (refused) this.browsing.refuse(refused);
  };

  /** The service has the reply. */
  private async goOn(n: number, verdict: Verdict, own: boolean): Promise<void> {
    const { document, browsing, notices } = this;
    const next = following(browsing.browsed.listed, n);
    this.drafts.drop(n);
    this.history.push(n);
    browsing.sent(n);
    if (!(await document.refresh())) {
      document.write(n, "");
      return notices.done(n, "toast.sent");
    }
    const issue = document.issue(n)!;
    const stays = visible(issue, this.store.state.filter);
    notices.done(n, issue.turn === "closed" ? "status.closed" : `verdict.${verdict.decision}.done`, true);
    if (this.isOpen(n)) {
      if (own) browsing.close();
      else browsing.focus(stays ? n : (next?.n ?? null), !stays);
    }
    this.store.screens.viewer.current?.stamp(n);
  }

  /** Whether the author is still at an issue, and has not opened another meanwhile. */
  private isOpen = (n: number) => this.store.state.focus === n;

  /** Take back the author's latest reply to an issue and show the issue again, with the text back in the reply box. */
  undo = async (n = this.history.at(-1)): Promise<void> => {
    if (n !== undefined && !this.busy()) await this.keepBusyWith(n, null, () => this.takeBack(n));
  };

  private async takeBack(n: number): Promise<void> {
    try {
      await this.drafts.confirm(n); // the service puts the text it gives back before the one begun since
      await this.api.retract(n);
    } catch (error) {
      return this.notTakenBack(n, error);
    }
    this.forget(n);
    this.drafts.drop(n);
    await this.document.refresh();
    this.notices.done(n, "toast.retracted");
    this.browsing.focus(n, true);
    this.store.screens.viewer.current?.stamp(n);
  }

  /** The latest reply to an issue is taken back, or cannot be any more: undo goes on with the one before. */
  private forget(n: number): void {
    const at = this.history.lastIndexOf(n);
    if (at >= 0) this.history.splice(at, 1);
  }

  /** Say why: the assistant may have answered since the issues were loaded; else the service knows. */
  private async notTakenBack(n: number, error: unknown): Promise<void> {
    if (!(error instanceof Refused)) return this.document.failed(error);
    const upToDate = await this.document.refresh();
    const answered = upToDate && this.document.issue(n)?.entries.at(-1)?.actor === "agent";
    if (!answered) return this.notices.refused(error.message);
    this.forget(n);
    this.notices.done(n, "toast.retract.failed");
  }

  /** A box drawn on a page becomes an issue, with the reply box ready for the comment. */
  note = (box: Rect): Promise<void> =>
    this.keepBusy(async () => {
      const { view } = this.store.state;
      if (!view?.built) return; // there is no page to draw on
      let n: number;
      try {
        n = await this.api.note(box, view.pdf_sha);
      } catch (error) {
        return this.notices.failed("review.note.failed", error);
      }
      this.knowDrawing();
      if (!(await this.document.refresh())) return;
      this.browsing.focus(n);
      this.store.screens.list.current?.write(n);
    });

  /** The author knows how to draw a box and need not be told any more. */
  knowDrawing = (): void => {
    remember("drawn", 1);
    this.store.set({ drawn: true });
  };

  /** Delete a comment that was never sent. */
  remove = async (n: number): Promise<void> => {
    if (!this.busy()) await this.keepBusy(() => this.withdraw(n));
  };

  private async withdraw(n: number): Promise<void> {
    try {
      await this.drafts.hold();
      await this.api.withdraw(n);
    } catch (error) {
      return this.notices.failed("review.delete.failed", error);
    }
    this.drafts.drop(n);
    if (this.isOpen(n)) this.browsing.close("jump");
    await this.document.refresh();
    this.notices.done(n, "toast.deleted");
  }
}
