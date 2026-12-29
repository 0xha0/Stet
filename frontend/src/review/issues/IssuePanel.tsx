import type { Ref } from "react";
import type { ListScreen } from "../state/screen";
import { IssueList, type ListActions, type ListProps } from "./IssueList";
import styles from "./IssuePanel.module.css";
import { Toolbar, type ToolbarProps } from "./toolbar/Toolbar";

/** The issues with the tools to go through them. The list comes once the document is loaded. */
export function IssuePanel({
  notice,
  help,
  searchField,
  list,
  actions,
  ...issues
}: ToolbarProps &
  Omit<ListProps, "browsed" | "actions" | "ref"> & {
    actions: ListActions;
    list?: Ref<ListScreen>;
  }) {
  const { browsed, filter, query } = issues;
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
        {browsed ? <IssueList {...issues} browsed={browsed} actions={actions} ref={list} /> : null}
      </div>
    </div>
  );
}
