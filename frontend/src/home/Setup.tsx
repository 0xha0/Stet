import { type ReactNode, useState } from "react";
import { cx } from "../shared/cx";
import { shortTime, t } from "../shared/i18n";
import { runsOn } from "../shared/system";
import type { Overview } from "../shared/types";
import { Button } from "../ui/Button";
import { CopyBox } from "../ui/CopyBox";
import { TextInput } from "../ui/Field";
import { Icon } from "../ui/Icon";
import { Segmented } from "../ui/Segmented";
import styles from "./Setup.module.css";

const url = `${location.origin}/mcp`;
const COMMANDS = {
  claude: `claude mcp add --transport http -s user stet ${url}`,
  codex: `codex mcp add stet --url ${url}`,
  other: JSON.stringify({ mcpServers: { stet: { type: "http", url } } }, null, 2),
};
type Client = keyof typeof COMMANDS;
const CLIENTS: { key: Client; content: string }[] = [
  { key: "claude", content: "Claude Code" },
  { key: "codex", content: "Codex" },
  { key: "other", content: t("home.connect.other") },
];
const REQUEST = t("prompt.connect", { url, claude: COMMANDS.claude, codex: COMMANDS.codex });

/** `sign`: the number of the step, or that it is done. */
function Step({ sign, title, met, children }: { sign: ReactNode; title: string; met?: boolean; children: ReactNode }) {
  return (
    <li className={cx(styles.step, met && styles.met)}>
      <span className={styles.sign}>{sign}</span>
      <div>
        <h3>{title}</h3>
        {children}
      </div>
    </li>
  );
}

function Connect({ seen, just }: { seen: string | null; just: boolean }) {
  const met = Boolean(seen);
  const [client, setClient] = useState<Client>("claude");
  const [shown, setShown] = useState(false);
  return (
    <Step
      sign={met ? <Icon name="ok" weight="bold" drawn={just ? "slow" : undefined} /> : "1"}
      title={t("home.connect")}
      met={met}
    >
      <div hidden={met && !shown}>
        <p>{t("home.connect.how")}</p>
        <CopyBox text={REQUEST} />
        <details>
          <summary>{t("home.connect.manual")}</summary>
          <div className={styles.clients}>
            <Segmented label={t("home.connect.client")} choices={CLIENTS} value={client} onPick={setClient} />
          </div>
          <CopyBox text={COMMANDS[client]} code />
        </details>
      </div>
      <div className={styles.state}>
        <span role="status">
          {seen ? t("home.connect.seen", { when: shortTime(seen) }) : t("home.connect.waiting")}
        </span>
        <Button look="quiet" hidden={!met} aria-expanded={shown} onClick={() => setShown((shown) => !shown)}>
          {t("home.connect.again")}
        </Button>
      </div>
    </Step>
  );
}

function example(root: string) {
  if (root) return `${root}/my-paper`;
  return runsOn("Windows") ? "C:\\Users\\you\\my-paper" : "/Users/you/my-paper";
}

/** `met`: an assistant is connected. `root`: the folder every document must be under; empty if any will do. */
function HandOver({ met, root }: { met: boolean; root: string }) {
  const [folder, setFolder] = useState("");
  // Windows copies a path in quotes
  const path = folder
      .trim()
      .replace(/^"|"$/g, "")
      .replace(/[\\/]+$/, "");
  const outside = Boolean(root) && path.startsWith("/") && path !== root && !path.startsWith(`${root}/`);
  return (
    <Step sign="2" title={t("home.hand")}>
      <p>{t(met ? "home.hand.how" : "home.hand.first")}</p>
      <div className={styles.folder}>
        <TextInput
          aria-label={t("home.hand.folder")}
          placeholder={example(root)}
          value={folder}
          onChange={(event) => setFolder(event.target.value)}
        />
      </div>
      <CopyBox text={t("prompt.document", { folder: path || t("prompt.document.folder"), url })} />
      <p className={cx(styles.hint, outside && styles.bad)}>
        {root ? t(outside ? "home.hand.outside" : "home.hand.under", { root }) : ""}
      </p>
    </Step>
  );
}

/** The way to the first document, or to another one. */
export function Setup({ overview, just }: { overview: Overview; just: boolean }) {
  return (
    <ol className={styles.steps}>
      <Connect seen={overview.agent_seen} just={just} />
      <HandOver met={Boolean(overview.agent_seen)} root={overview.root} />
      {overview.documents.length ? null : (
        <Step sign="3" title={t("home.read")}>
          <p>{t("home.read.how")}</p>
        </Step>
      )}
    </ol>
  );
}
