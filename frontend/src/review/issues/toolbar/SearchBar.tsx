import { type Ref, useImperativeHandle, useRef } from "react";
import { t } from "../../../shared/i18n";
import { SearchField } from "../../../ui/Field";
import type { SearchScreen } from "../../state/screen";

/** The search among the issues. Enter opens the first one found. */
export function SearchBar({
  query,
  onSearch,
  onFirst,
  ref,
}: {
  query: string;
  onSearch: (query: string | null) => void;
  onFirst: () => void;
  ref?: Ref<SearchScreen>;
}) {
  const field = useRef<HTMLInputElement>(null);
  useImperativeHandle(ref, () => field.current!, []);
  return (
    <SearchField
      ref={field}
      value={query}
      label={t("review.search")}
      hint={t("review.search.hint")}
      closeLabel={t("review.search.close")}
      onChange={onSearch}
      onEnter={onFirst}
      onClose={() => onSearch(null)}
    />
  );
}
