import { displayCase } from "./display";
import styles from "./billetterie.module.css";

/** Title in the display font; assistive technologies read the original text. */
export default function DisplayText({ children, className = "" }: { children: string; className?: string }) {
  return (
    <span className={`${styles.display} ${className}`}>
      <span aria-hidden>{displayCase(children)}</span>
      <span className="sr-only">{children}</span>
    </span>
  );
}
