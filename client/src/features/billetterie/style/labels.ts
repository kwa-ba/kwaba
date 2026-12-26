import type { CodeShape, HallPart } from "./types";

/** Names of the back-office, in French. */
export const PARTS: { value: HallPart; label: string }[] = [
  { value: "cloths", label: "Nappes" }, { value: "chairs", label: "Chaises" }, { value: "flowers", label: "Fleurs" },
  { value: "walls", label: "Murs" }, { value: "carpet", label: "Tapis" }, { value: "stage", label: "Scène" },
];
export const SHAPES: { value: CodeShape; label: string; help: string }[] = [
  { value: "round", label: "Rond", help: "Initiales au centre" }, { value: "soft", label: "Doux", help: "Initiales au centre" },
  { value: "square", label: "Carré", help: "Initiales au centre" }, { value: "classic", label: "Classique", help: "Le plus sûr" },
];
