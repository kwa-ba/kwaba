import { useMemo } from "react";
import { toneHex } from "./colours";
import { drawCode } from "./code";
import type { EventStyle } from "./types";

/** QR code in the colours, the shape and with the initials of the event. */
export default function CodePicture({ text, style, title, className, ref }: {
  text: string; style: Pick<EventStyle, "colours" | "code">; title?: string; className?: string; ref?: React.Ref<SVGSVGElement>;
}) {
  const { shape, initials } = style.code;
  // The classic one, the safest, keeps its centre whole
  const shown = shape === "classic" ? "" : initials;
  const drawing = useMemo(() => drawCode(text, shape, !!shown), [text, shape, shown]);
  const [dots, marks, background] = [style.code.dots, style.code.marks, style.code.background].map((tone) => toneHex(tone, style.colours));
  const middle = drawing.size / 2;
  return (
    <svg ref={ref} xmlns="http://www.w3.org/2000/svg" viewBox={`0 0 ${drawing.size} ${drawing.size}`} className={className}
      {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}>
      <rect width={drawing.size} height={drawing.size} rx={2} fill={background} />
      <path d={drawing.dots} fill={dots} />
      <g fill={marks}>
        {drawing.marks.map((d) => <path key={d} d={d} fillRule="evenodd" />)}
        {drawing.hearts.map((h) => <rect key={`${h.x}-${h.y}`} x={h.x} y={h.y} width={h.side} height={h.side} rx={h.rounding} />)}
      </g>
      {shown && (
        <>
          <circle cx={middle} cy={middle} r={drawing.centre} fill={background} stroke={marks} strokeWidth={0.25} />
          <text x={middle} y={middle} dy="0.35em" textAnchor="middle" fontFamily="var(--font-card), Georgia, serif" fontWeight={700} fontSize={drawing.centre * (shown.length > 3 ? 0.62 : 0.8)} fill={marks}>{shown}</text>
        </>
      )}
    </svg>
  );
}
