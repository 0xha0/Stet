import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/base.css";

// "/" lists the documents, "/p/<project>/" shows one; each brings its own code and styles.
const Home = lazy(() => import("./home/Home"));
const ReviewPage = lazy(() => import("./review/ReviewPage"));

const slug = location.pathname.match(/^\/p\/([^/]+)\//)?.[1];
document.documentElement.lang = LANG;

const root = document.createElement("div");
root.id = "root";
document.body.append(root);
createRoot(root).render(
  <StrictMode>
    <Suspense>{slug ? <ReviewPage slug={decodeURIComponent(slug)} /> : <Home />}</Suspense>
  </StrictMode>,
);
