export interface NamedColour { name: string; hex: string }

/** One of the colours of the event, by its rank (null: white), lighter (shade above 0) or darker (below). */
export interface Tone { colour: number | null; shade: number }

export type HallPart = "cloths" | "chairs" | "flowers" | "walls" | "carpet" | "stage";
export type CodeShape = "round" | "soft" | "square" | "classic";

export interface CodeStyle { shape: CodeShape; initials: string; dots: Tone; marks: Tone; background: Tone }

/** Look of an event (ADR-074): four colours at most, used everywhere. */
export interface EventStyle {
  colours: NamedColour[];
  parts: Record<HallPart, Tone>;
  code: CodeStyle;
  guests: { wear: number[]; avoid: NamedColour[] };
}
