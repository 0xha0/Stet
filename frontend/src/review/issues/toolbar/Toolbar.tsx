import type { ReactNode, Ref } from "react";
import { cx } from "../../../shared/cx";
import { t } from "../../../shared/i18n";
import { ToolButton } from "../../../ui/Tool";
import type { Browsed, Filter, Notice } from "../../state/model";
import type { SearchScreen } from "../../state/screen";
import { SearchBar } from "./SearchBar";
import { StatusFilter } from "./StatusFilter";
import { Place, Steps } from "./Steps";
import { Toast } from "./Toast";
import styles from "./Toolbar.module.css";

interface ToolbarActions {
  pickFilter: (filter: Filter) => void;
  step: (by: 1 | -1) => void;
  /** Search for a text; null closes the search. */
  search: (query: string | null) => void;
  /** Open the first issue found. */
  first: () => void;
  /** Take back the latest reply. */
  undo: () => void;
}

export interface ToolbarProps {
  /** null while nothing is loaded */
  browsed: Browsed | null;
  filter: Filter;
  query: string | null;
  notice: Notice;
  /** what explains the shortcuts */
  help: ReactNode;
  actions: ToolbarActions;
  searchField?: Ref<SearchScreen>;
}

/** What chooses and goes through the issues. On a narrow screen the place in the list makes room for the notice. */
export function Toolbar({ browsed, filter, query, notice, help, actions, searchField }: ToolbarProps) {
  return (
    <>
      <div className={styles.filter}>
        <StatusFilter counts={browsed?.counts ?? null} value={filter} onPick={actions.pickFilter} />
      </div>
      <div className={styles.row}>
        <Steps browsed={browsed} onStep={actions.step} />
        <div className={cx(styles.place, notice.shown && styles.yields)}>
          {browsed ? <Place browsed={browsed} /> : null}
        </div>
        <div className={styles.toast}>
          <Toast notice={notice} onUndo={() => actions.undo()} />
        </div>
        <div className={styles.find}>
          <ToolButton
            icon="search"
            finger="compact"
            label={t("review.search")}
            shortcut="/"
            aria-expanded={query !== null}
            onClick={() => actions.search(query === null ? "" : null)}
          />
        </div>
        <div className={styles.help}>{help}</div>
      </div>
      {query === null ? null : (
        <div className={styles.search}>
          <SearchBar query={query} onSearch={actions.search} onFirst={actions.first} ref={searchField} />
        </div>
      )}
    </>
  );
}
