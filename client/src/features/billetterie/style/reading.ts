import type jsQRType from "jsqr";

export type Reading = "net" | "petit" | "sombre" | "de biais";

const SIDE = 480;

/** Ways a phone may see the code at the entrance: straight, small, in a dark room, at an angle. */
const VIEWS: Record<Reading, { side: number; draw: (context: CanvasRenderingContext2D, image: HTMLImageElement, side: number) => void }> = {
  net: { side: SIDE, draw: (c, image, side) => c.drawImage(image, 0, 0, side, side) },
  petit: { side: 200, draw: (c, image, side) => c.drawImage(image, 0, 0, side, side) },
  sombre: {
    side: SIDE,
    draw: (c, image, side) => { c.drawImage(image, 0, 0, side, side); c.fillStyle = "rgba(0,0,0,.6)"; c.fillRect(0, 0, side, side); },
  },
  "de biais": {
    side: SIDE,
    draw: (c, image, side) => {
      c.fillStyle = "#fff";
      c.fillRect(0, 0, side, side);
      c.translate(side / 2, side / 2);
      c.transform(0.98, 0.14, -0.1, 0.9, 0, 0);
      c.drawImage(image, -side * 0.42, -side * 0.42, side * 0.84, side * 0.84);
    },
  },
};

/** Reads the drawn code again, like the reception will: the views where it failed, none if all is well. */
export async function failedReadings(svg: SVGSVGElement, text: string): Promise<Reading[]> {
  const copy = svg.cloneNode(true) as SVGSVGElement;
  copy.setAttribute("width", String(SIDE));
  copy.setAttribute("height", String(SIDE));
  const image = new Image();
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
  await image.decode();
  const jsQR: typeof jsQRType = (await import("jsqr")).default;
  return (Object.keys(VIEWS) as Reading[]).filter((name) => {
    const { side, draw } = VIEWS[name];
    const canvas = document.createElement("canvas");
    canvas.width = side;
    canvas.height = side;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (!context) return true;
    draw(context, image, side);
    const { data } = context.getImageData(0, 0, side, side);
    return jsQR(data, side, side, { inversionAttempts: "dontInvert" })?.data !== text;
  });
}
