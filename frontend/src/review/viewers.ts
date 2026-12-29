import type { ComponentType } from "react";
import type { ViewerName } from "../shared/types";
import { Pages } from "./pages/Pages";
import type { ViewerProps } from "./viewer";

/** The viewers by the name that the service gives with a document: the `viewer` of its format (src/stet/formats). */
export const VIEWERS: Record<ViewerName, ComponentType<ViewerProps>> = { pages: Pages };
