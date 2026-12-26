import { shaded, toneHex } from "./colours";
import { HALL_BOX, hallShapes } from "./hall";
import type { EventStyle } from "./types";

/** Preview of a typical hall in the colours of the event: a help to choose, not the real hall. */
export default function HallPicture({ style, className }: { style: EventStyle; className?: string }) {
  const walls = toneHex(style.parts.walls, style.colours);
  const fixed = { floor: shaded(walls, -8), window: "#FFF6DF", shadow: "#00000033" };
  return (
    <svg viewBox={HALL_BOX} role="img" aria-label="Aperçu d'une salle type aux couleurs de l'événement" className={className}>
      <rect width="100%" height="100%" fill={shaded(walls, 30)} />
      {hallShapes().map((shape, index) => (
        <polygon key={index} points={shape.points} fillOpacity={shape.opacity} stroke="#00000018" strokeWidth={0.6}
          fill={shape.fill in fixed ? fixed[shape.fill as keyof typeof fixed] : toneHex(style.parts[shape.fill as keyof EventStyle["parts"]], style.colours)} />
      ))}
    </svg>
  );
}
