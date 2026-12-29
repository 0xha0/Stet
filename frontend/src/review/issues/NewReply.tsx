import { useEffect, useState } from "react";
import { t } from "../../shared/i18n";
import { smooth } from "../../shared/motion";
import { Icon } from "../../ui/Icon";
import styles from "./NewReply.module.css";

/** A sign that a reply came in below what the author sees, for as long as it is out of sight; a click goes there.
 * `seq`: the latest reply; `place`: where it stands; `covered`: how much of the bottom of the window lies under the
 * reply box. */
export function NewReply({
  seq,
  place,
  covered,
}: {
  seq: number;
  place: () => HTMLElement | null;
  covered: () => number;
}) {
  const [seen, setSeen] = useState(seq);
  useEffect(() => {
    const node = place();
    if (seq === seen || !node) return;
    const watch = new IntersectionObserver(
      ([{ isIntersecting }]) => {
        if (isIntersecting) setSeen(seq);
      },
      { rootMargin: `0px 0px -${covered() + 24}px` },
    );
    watch.observe(node);
    return () => watch.disconnect();
  });
  if (seq === seen) return null;
  return (
    <button
      type="button"
      className={styles.sign}
      onClick={() => place()?.scrollIntoView({ block: "center", behavior: smooth() })}
    >
      <Icon name="down" />
      {t("reply.arrived")}
    </button>
  );
}
