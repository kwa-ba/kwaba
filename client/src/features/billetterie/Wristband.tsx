import { useId } from "react";
import { displayCase } from "./display";
import styles from "./billetterie.module.css";

const FRONT = "M12 52A148 44 0 0 0 308 52L299 122A139 46 0 0 1 21 122Z";
/** Longest title that fits on the visible side of the wristband. */
const TITLE_MAX = 22;

/** Decorative wristband in the colour of the chosen category. */
export default function Wristband({ title, detail }: { title: string; detail: string }) {
  const id = useId();
  const text = title.length > TITLE_MAX ? `${title.slice(0, TITLE_MAX - 1).trimEnd()}…` : title;
  return (
    <svg className={styles.band} viewBox="0 0 320 178" aria-hidden>
      <defs>
        <linearGradient id={`${id}shine`}>
          <stop offset="0" stopColor="#000" stopOpacity=".42" />
          <stop offset=".2" stopColor="#fff" stopOpacity=".12" />
          <stop offset=".42" stopColor="#fff" stopOpacity=".5" />
          <stop offset=".7" stopColor="#fff" stopOpacity="0" />
          <stop offset="1" stopColor="#000" stopOpacity=".46" />
        </linearGradient>
        <linearGradient id={`${id}inside`} x2="0" y2="1">
          <stop offset="0" stopOpacity=".25" />
          <stop offset="1" stopOpacity=".62" />
        </linearGradient>
        <clipPath id={`${id}ring`}><ellipse cx="160" cy="52" rx="146" ry="42" /></clipPath>
        <clipPath id={`${id}front`}><path d={FRONT} /></clipPath>
        <path id={`${id}line1`} d="M14 91A146 45 0 0 0 306 91" />
        <path id={`${id}line2`} d="M18 112A142 45 0 0 0 302 112" />
      </defs>
      <g clipPath={`url(#${id}ring)`}>
        <rect width="320" height="100" data-accent="" />
        <rect width="320" height="100" fill={`url(#${id}inside)`} />
        <ellipse cx="160" cy="112" rx="139" ry="44" fill="#071a18" />
      </g>
      <path d={FRONT} data-accent="" />
      <path d={FRONT} fill={`url(#${id}shine)`} />
      <path d="M12 52A148 44 0 0 0 308 52" fill="none" stroke="#fff" strokeOpacity=".65" strokeWidth="1.6" />
      <g clipPath={`url(#${id}front)`} fill="#10231f">
        <text className={styles.display} fontSize="18">
          <textPath href={`#${id}line1`} startOffset="50%" textAnchor="middle">{displayCase(text)}</textPath>
        </text>
        <text fontSize="10" fontWeight="600" letterSpacing="1.5">
          <textPath href={`#${id}line2`} startOffset="50%" textAnchor="middle">{detail}</textPath>
        </text>
      </g>
    </svg>
  );
}
