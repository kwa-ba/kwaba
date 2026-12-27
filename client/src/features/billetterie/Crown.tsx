import { useId } from "react";
import { AFRICA, BAND, curve, edge, engraving, letterSize, onCrown, surface, tips } from "./crown-shape";
import styles from "./billetterie.module.css";

const zero = () => 0;
const FRONT = surface(-90, 90, zero, edge);
const BACK = surface(90, 270, zero, edge);
const BAND_FRONT = surface(-90, 90, () => 3, () => BAND - 3);
/** Opacity of the names of the partners: their light edge, then their letters. */
const WATERMARK = [0.5, 0.42];
const HEAD = onCrown(0, 96);
/** Africa stands on the front tip. */
const AFRICA_HEIGHT = 78;
const africa = (dx = 0, dy = 0) => `translate(${HEAD.x + dx} ${HEAD.y - AFRICA_HEIGHT + 3 + dy}) scale(${AFRICA_HEIGHT / 100})`;

/** Royal crown of an event, Africa on its front tip, with the names of the partners engraved on the band. */
export default function Crown({ partners, detail }: { partners: string[]; detail: string }) {
  const id = useId();
  const url = (name: string) => `url(#${id}${name})`;
  const lines = engraving(partners.length ? partners : [detail]).map((text) => text.toLocaleUpperCase("fr"));
  const size = letterSize(lines);
  const gap = size * 1.32;
  const heightOf = (index: number) => BAND / 2 - size * 0.36 + ((lines.length - 1) / 2 - index) * gap;
  return (
    <svg className={styles.crown} viewBox="0 0 320 222" aria-hidden>
      <defs>
        <linearGradient id={`${id}gold`}>
          <stop offset="0" stopColor="#6d4309" /><stop offset=".14" stopColor="#c98a1f" /><stop offset=".34" stopColor="#ffe9a8" />
          <stop offset=".5" stopColor="#f0bb48" /><stop offset=".68" stopColor="#ffdf8d" /><stop offset=".86" stopColor="#b97a17" /><stop offset="1" stopColor="#5d3807" />
        </linearGradient>
        <linearGradient id={`${id}inside`} x2="0" y2="1"><stop offset="0" stopColor="#a87420" /><stop offset="1" stopColor="#3b2405" /></linearGradient>
        <linearGradient id={`${id}rim`}><stop offset="0" stopColor="#8a5a10" /><stop offset=".35" stopColor="#fff6d2" /><stop offset=".7" stopColor="#ffe9a8" /><stop offset="1" stopColor="#7a4c0b" /></linearGradient>
        <linearGradient id={`${id}relief`} x2="1" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".55" /><stop offset=".45" stopColor="#fff" stopOpacity="0" /><stop offset="1" stopOpacity=".4" /></linearGradient>
        <radialGradient id={`${id}ball`} cx=".35" cy=".3"><stop offset="0" stopColor="#fffbe6" /><stop offset=".45" stopColor="#f0bb48" /><stop offset="1" stopColor="#7a4c0b" /></radialGradient>
        {lines.map((_, i) => <path key={i} id={`${id}line${i}`} d={curve(heightOf(i), 85)} />)}
      </defs>

      <path d={BACK} fill={url("inside")} stroke="#e2ab45" strokeWidth="1.2" strokeLinejoin="round" />
      {tips(-180, -91).concat(tips(91, 180)).map((tip) => <circle key={tip.angle} cx={tip.x} cy={tip.y - 3} r="4.5" fill={url("ball")} opacity=".8" />)}
      {/* Velvet lining, in the colour of the category */}
      <path d={surface(90, 270, zero, () => 50)} data-accent="" />
      <path d={surface(90, 270, zero, () => 50)} fill="#000" opacity=".38" />

      <path d={FRONT} fill={url("gold")} stroke={url("rim")} strokeWidth="1.6" strokeLinejoin="round" />
      <path d={BAND_FRONT} fill="#fff3c9" opacity=".2" />
      {[2, BAND].map((height) => (
        <g key={height} fill="none">
          <path d={curve(height - 1.6)} stroke="#5d3807" strokeOpacity=".55" strokeWidth="1.4" />
          <path d={curve(height)} stroke={url("rim")} strokeWidth="2.4" />
        </g>
      ))}
      {[-67.5, -45, -22.5, 22.5, 45, 67.5].map((angle) => {
        const { x, y } = onCrown(angle, angle % 45 ? BAND + 6.5 : BAND + 15);
        const width = Math.cos((angle * Math.PI) / 180);
        const r = angle % 45 ? 3 : 5.4;
        return (
          <g key={angle}>
            <ellipse cx={x} cy={y} rx={r * width + 1.3} ry={r + 1.3} fill="#6d4309" />
            <ellipse cx={x} cy={y} rx={r * width} ry={r} data-accent="" />
            <ellipse cx={x} cy={y} rx={r * width} ry={r} fill={url("relief")} />
          </g>
        );
      })}
      {tips(-90, 90).filter((tip) => tip.angle !== 0).map((tip) => <circle key={tip.angle} cx={tip.x} cy={tip.y - 4} r="6" fill={url("ball")} />)}

      <path d={AFRICA} transform={africa(2.2, 2.4)} fill="#5d3807" stroke="#5d3807" strokeWidth="7" strokeLinejoin="round" />
      <path d={AFRICA} transform={africa()} fill={url("rim")} stroke={url("rim")} strokeWidth="7" strokeLinejoin="round" />
      <path d={AFRICA} transform={africa()} data-accent="" />
      <path d={AFRICA} transform={africa()} fill={url("relief")} />

      {/* Engraving: a light edge under dark letters. The partners stay in the background, like a watermark in the gold */}
      {["#fff6d2", partners.length ? "#7a4704" : "#3a2203"].map((colour, layer) => (
        <g key={colour} fill={colour} opacity={partners.length ? WATERMARK[layer] : 1} transform={layer ? undefined : "translate(.5 .9)"} fontWeight="800" fontSize={size} letterSpacing=".4">
          {lines.map((text, i) => (
            <text key={i}><textPath href={`#${id}line${i}`} startOffset="50%" textAnchor="middle">{text}</textPath></text>
          ))}
        </g>
      ))}
    </svg>
  );
}
