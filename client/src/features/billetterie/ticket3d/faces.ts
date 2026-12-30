import { displayCase } from "../display";

/**
 * What the 3D ticket shows. Neither the code nor the number: this one is made to be shown around and captured, and
 * whoever has the code can enter.
 */
export interface TicketFaces {
  label: string; title: string; holder: string; places: string; date: string; place: string;
  poster: string | null;
  colour: { main: string; light: string };
  /** Families of the page, as CSS gives them. */
  fonts: { display: string; text: string };
}

// Size of the drawing, and shape shared with the 3D ticket: corners, side notches, height of the tear line
export const FACE = { width: 900, height: 1500, corner: 70, notch: 46, tear: 1130 } as const;
const { width: W, height: H, notch: N, tear: Y } = FACE;
const INK = "#10231f";
const SOFT = "#d3dfdc";
const LOGO = "/brand/kwaba-logo-blanc.png";

/** Angle where a released ticket comes to rest: always one of its two sides, further when it was thrown. */
export const restingAngle = (angle: number, speed: number) => Math.round((angle + speed * 9) / Math.PI) * Math.PI;

function load(src: string | null): Promise<HTMLImageElement | null> {
  if (!src) return Promise.resolve(null);
  return new Promise((resolve) => {
    const image = new Image();
    // A picture of another site would make the canvas unreadable for WebGL: refused here, the pattern replaces it
    image.crossOrigin = "anonymous";
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = src;
  });
}

function face(colour: string) {
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const g = canvas.getContext("2d");
  if (!g) throw new Error("No canvas");
  const ground = g.createLinearGradient(0, 0, W, H);
  ground.addColorStop(0, "#17443d");
  ground.addColorStop(0.5, "#0b2925");
  ground.addColorStop(1, "#12574c");
  g.fillStyle = ground;
  g.fillRect(0, 0, W, H);
  const glow = g.createRadialGradient(W, H * 0.7, 0, W, H * 0.7, 700);
  glow.addColorStop(0, `${colour}55`);
  glow.addColorStop(1, `${colour}00`);
  g.fillStyle = glow;
  g.fillRect(0, 0, W, H);
  g.textAlign = "center";
  return { canvas, g };
}

/** One centred line, made smaller until it fits. */
function line(g: CanvasRenderingContext2D, text: string, y: number, size: number, weight: number, family: string, colour: string) {
  const room = W - 110;
  const font = (px: number) => { g.font = `${weight} ${px}px ${family}`; };
  font(size);
  const wide = g.measureText(text).width;
  if (wide > room) font(Math.max(24, Math.floor((size * room) / wide)));
  g.fillStyle = colour;
  g.fillText(text, W / 2, y, room);
}

function tearLine(g: CanvasRenderingContext2D) {
  g.strokeStyle = "#ffffff88";
  g.lineWidth = 5;
  g.setLineDash([20, 16]);
  g.beginPath();
  g.moveTo(N + 20, Y);
  g.lineTo(W - N - 20, Y);
  g.stroke();
  g.setLineDash([]);
}

function diamonds(g: CanvasRenderingContext2D, colour: string, x: number, y: number, columns: number, rows: number) {
  g.strokeStyle = `${colour}66`;
  g.lineWidth = 5;
  for (let row = 0; row < rows; row++) for (let column = 0; column < columns; column++) {
    const [a, b] = [x + column * 112, y + row * 112];
    for (const r of [44, 22]) {
      g.beginPath();
      g.moveTo(a, b - r);
      g.lineTo(a + r, b);
      g.lineTo(a, b + r);
      g.lineTo(a - r, b);
      g.closePath();
      g.stroke();
    }
  }
}

function drawLogo(g: CanvasRenderingContext2D, logo: HTMLImageElement | null, width: number, y: number) {
  if (logo) g.drawImage(logo, (W - width) / 2, y, width, (width * logo.height) / logo.width);
}

/** The poster whole, whatever its shape: its own text is never cut. */
function drawPoster(g: CanvasRenderingContext2D, poster: HTMLImageElement | null, colour: string) {
  const [room, height] = [W - 200, 570];
  const scale = poster ? Math.min(room / poster.width, height / poster.height) : 1;
  const [w, h] = poster ? [poster.width * scale, poster.height * scale] : [height, height];
  const [x, y] = [(W - w) / 2, 312 + (height - h) / 2];
  g.save();
  g.beginPath();
  g.roundRect(x, y, w, h, 36);
  g.clip();
  if (poster) g.drawImage(poster, x, y, w, h);
  else diamonds(g, colour, x + 61, y + 61, 5, 5);
  g.restore();
}

/** Both sides of the ticket. */
export async function drawFaces(ticket: TicketFaces): Promise<{ front: HTMLCanvasElement; back: HTMLCanvasElement }> {
  const { colour, fonts } = ticket;
  const label = displayCase(ticket.label);
  const [logo, poster] = await Promise.all([load(LOGO), load(ticket.poster), document.fonts.load(`60px ${fonts.display}`, label).catch(() => [])]);

  const front = face(colour.main);
  const head = front.g.createLinearGradient(0, 0, W, 250);
  head.addColorStop(0, colour.light);
  head.addColorStop(1, colour.main);
  front.g.fillStyle = head;
  front.g.fillRect(0, 0, W, 270);
  line(front.g, label, 145, 96, 400, fonts.display, INK);
  line(front.g, ticket.title, 215, 42, 600, fonts.text, INK);
  drawPoster(front.g, poster, colour.main);
  line(front.g, ticket.holder, 975, 62, 700, fonts.text, "#fff");
  line(front.g, ticket.places, 1045, 38, 400, fonts.text, SOFT);
  tearLine(front.g);
  line(front.g, ticket.date, 1245, 46, 600, fonts.text, "#fff");
  line(front.g, ticket.place, 1312, 40, 400, fonts.text, SOFT);
  drawLogo(front.g, logo, 190, 1375);

  const back = face(colour.main);
  diamonds(back.g, colour.main, 60, 60, 8, 10);
  back.g.fillStyle = "#0b2925ee";
  back.g.beginPath();
  back.g.roundRect(120, 400, W - 240, 330, 50);
  back.g.fill();
  drawLogo(back.g, logo, 460, 510);
  tearLine(back.g);
  line(back.g, label, 1290, 84, 400, fonts.display, colour.light);
  line(back.g, "kwa-ba.com", 1375, 44, 600, fonts.text, "#fff");
  return { front: front.canvas, back: back.canvas };
}
