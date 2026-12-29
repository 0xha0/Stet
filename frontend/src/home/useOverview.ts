import { useEffect, useState } from "react";
import { overview } from "../shared/api";
import { merged } from "../shared/same";
import type { Overview } from "../shared/types";

interface Home {
  overview: Overview | null;
  just: boolean;
  failed: boolean;
}

function receive(home: Home, next: Overview): Home {
  if (!home.overview) return { overview: next, just: false, failed: false };
  const latest = merged(home.overview, next, { documents: ({ project }) => project });
  if (latest === home.overview) return home.failed ? { ...home, failed: false } : home;
  return { overview: latest, just: Boolean(latest.agent_seen && !home.overview.agent_seen), failed: false };
}

/** What the home page shows, read again every 3 s while the page is visible. `just`: the assistant connected with the
 * last change. `failed`: the last request had no answer; the overview is then the last one received. */
export function useOverview(): Home {
  const [home, setHome] = useState<Home>({ overview: null, just: false, failed: false });

  useEffect(() => {
    let live = true;
    const refresh = async () => {
      try {
        const next = await overview();
        if (live) setHome((home) => receive(home, next));
      } catch {
        if (live) setHome((home) => (home.failed ? home : { ...home, failed: true }));
      }
    };
    const refreshVisible = () => {
      if (!document.hidden) refresh();
    };
    refresh();
    const timer = setInterval(refreshVisible, 3000);
    document.addEventListener("visibilitychange", refreshVisible);
    return () => {
      live = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refreshVisible);
    };
  }, []);

  return home;
}
