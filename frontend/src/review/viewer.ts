// What a viewer is: the part on the left that shows the document and the places of its issues.
import type { Ref } from "react";
import type { BuiltView, Rect } from "../shared/types";
import type { Filter } from "./state/model";
import type { ViewerScreen } from "./state/screen";

export interface ViewerProps {
  slug: string;
  view: BuiltView;
  focus: number | null;
  /** the issue under the pointer */
  hot: number | null;
  /** the issues with a reply the author has not opened */
  news: ReadonlySet<number>;
  filter: Filter;
  /** The document keeps its colours in the dark. */
  original: boolean;
  onHover: (n: number | null) => void;
  onPick: (n: number) => void;
  onPickMark: (key: string) => void;
  /** A box was drawn; settles once the comment is there, and never rejects. */
  onBox: (box: Rect) => Promise<void>;
  ref?: Ref<ViewerScreen>;
}
