import { displayFont } from "./font";
import styles from "./billetterie.module.css";

/** Dark background with its lights, common to the ticketing pages. */
export default function Stage({ children }: { children: React.ReactNode }) {
  return (
    <div className={`${displayFont.variable} ${styles.stage}`}>
      <span aria-hidden className={`${styles.glow} ${styles.glowTop}`} />
      <span aria-hidden className={`${styles.glow} ${styles.glowLeft}`} />
      <span aria-hidden className={`${styles.glow} ${styles.glowRight}`} />
      <div className={styles.wrap}>{children}</div>
    </div>
  );
}
