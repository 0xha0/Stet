import type { Ref } from "react";
import type { Handing } from "../state/model";
import type { ListScreen } from "../state/screen";
import { HandOver, type HandOverActions } from "./HandOver";
import { IssueList, type ListActions, type ListProps } from "./IssueList";
import styles from "./IssuePanel.module.css";
import { Toolbar, type ToolbarProps } from "./toolbar/Toolbar";

/** The issues with the tools to go through them, and the way from there to the assistant. The list comes once the
 * document is loaded. */
export function IssuePanel({
  notice,
  help,
  searchField,
  list,
  actions,
  handing,
  ...issues
}: ToolbarProps &
  Omit<ListProps, "browsed" | "comes" | "actions" | "ref"> & {
    /** null while it is not known */
    handing: Handing | null;
    actions: ListActions & HandOverActions;
    list?: Ref<ListScreen>;
  }) {
  const { browsed, filter, query } = issues;
  const comes = Boolean(handing?.comes);
  return (
    <div className={styles.panel}>
      <Toolbar
        browsed={browsed}
        filter={filter}
        query={query}
        notice={notice}
        help={help}
        actions={actions}
        searchField={searchField}
      />
      <div className={styles.list}>
        {browsed ? <IssueList {...issues} browsed={browsed} comes={comes} actions={actions} ref={list} /> : null}
      </div>
      {handing ? <HandOver handing={handing} actions={actions} /> : null}
    </div>
  );
}
