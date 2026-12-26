import { displayFont } from "./font";
import styles from "./billetterie.module.css";

/** Dark background with its lights, common to the ticketing pages; the poster of the event colours it. */
export default function Stage({ children, backdrop }: { children: React.ReactNode; backdrop?: string | null }) {
  return (
    <div className={`${displayFont.variable} ${styles.stage}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {backdrop && <img src={backdrop} alt="" aria-hidden className={styles.backdrop} />}
      <span aria-hidden className={`${styles.glow} ${styles.glowTop}`} />
      <span aria-hidden className={`${styles.glow} ${styles.glowLeft}`} />
      <span aria-hidden className={`${styles.glow} ${styles.glowRight}`} />
      <div className={styles.wrap}>{children}</div>
    </div>
  );
}
