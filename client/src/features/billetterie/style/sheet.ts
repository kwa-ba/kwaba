import { toneHex } from "./colours";
import { PARTS } from "./labels";
import type { EventStyle } from "./types";

const [WIDTH, ROW, MARGIN] = [1200, 130, 70];

/** Picture with the exact codes, for the decorator, the printer or the tailor. */
export async function colourSheet(title: string, { colours, parts, guests }: EventStyle): Promise<Blob | null> {
  const wear = guests.wear.map((rank) => colours[rank]);
  const rows = [
    ...colours.map((c) => ({ hex: c.hex, name: c.name, use: "Couleur de l'événement" })),
    ...PARTS.map(({ value, label }) => ({ hex: toneHex(parts[value], colours), name: label, use: "Salle" })),
    ...wear.map((c) => ({ hex: c.hex, name: c.name, use: "Tenue des invités" })),
    ...guests.avoid.map((c) => ({ hex: c.hex, name: c.name, use: "À éviter pour les invités" })),
  ];
  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = 250 + rows.length * ROW + 110;
  const c = canvas.getContext("2d");
  if (!c) return null;
  c.fillStyle = "#FFFFFF";
  c.fillRect(0, 0, canvas.width, canvas.height);
  c.fillStyle = "#1F2937";
  c.font = "700 52px sans-serif";
  c.fillText("Fiche couleurs", MARGIN, 110);
  c.font = "400 34px sans-serif";
  c.fillText(title, MARGIN, 170, WIDTH - 2 * MARGIN);
  rows.forEach(({ hex, name, use }, index) => {
    const y = 230 + index * ROW;
    c.fillStyle = hex;
    c.fillRect(MARGIN, y, 220, ROW - 26);
    c.strokeStyle = "#00000033";
    c.strokeRect(MARGIN, y, 220, ROW - 26);
    c.fillStyle = "#1F2937";
    c.font = "700 36px sans-serif";
    c.fillText(name, MARGIN + 260, y + 45, 470);
    c.font = "400 28px sans-serif";
    c.fillText(use, MARGIN + 260, y + 85, 470);
    c.font = "700 38px monospace";
    c.fillText(hex, WIDTH - MARGIN - 200, y + 62);
  });
  c.fillStyle = "#5F6B6C";
  c.font = "400 26px sans-serif";
  c.fillText("Une couleur change entre un écran, un papier et un tissu : demandez un échantillon avant de commander.", MARGIN, canvas.height - 50, WIDTH - 2 * MARGIN);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
}
