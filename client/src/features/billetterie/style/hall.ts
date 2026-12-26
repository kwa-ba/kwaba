import type { HallPart } from "./types";

type Point = [number, number, number];
export interface Shape { points: string; fill: HallPart | "floor" | "window" | "shadow"; opacity?: number }

const [WIDTH, HEIGHT, ZOOM, NEAR] = [600, 380, 0.95, 0.35];
export const HALL_BOX = `0 0 ${WIDTH} ${HEIGHT}`;

const minus = (a: Point, b: Point): Point => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Point, b: Point): Point => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: Point): Point => { const l = Math.sqrt(dot(a, a)); return [a[0] / l, a[1] / l, a[2] / l]; };

const EYE: Point = [-9, -15, 8.5];
const FORWARD = unit(minus([0, 2, 0.6], EYE));
const RIGHT = unit(cross(FORWARD, [0, 0, 1]));
const UP = cross(RIGHT, FORWARD);

/** A typical reception hall, seen from the door: twelve round tables, a stage and a carpet. Drawn once, coloured after. */
function drawHall(): Shape[] {
  const shapes: (Shape & { depth: number })[] = [];
  const add = (corners: Point[], fill: Shape["fill"], bias = 0, opacity?: number) => {
    const seen = corners.map((p) => { const v = minus(p, EYE); return [dot(v, RIGHT), dot(v, UP), dot(v, FORWARD)] as Point; });
    // What is behind the eye is cut off
    const front = seen.flatMap((b, k) => {
      const a = seen[(k + seen.length - 1) % seen.length];
      const out: Point[] = [];
      if (a[2] < NEAR !== b[2] < NEAR) {
        const t = (NEAR - a[2]) / (b[2] - a[2]);
        out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), NEAR]);
      }
      if (b[2] >= NEAR) out.push(b);
      return out;
    });
    if (front.length < 3) return;
    const points = front.map(([x, y, z]) => `${(WIDTH / 2 + (ZOOM * WIDTH * x) / z).toFixed(1)},${(HEIGHT / 2 - (ZOOM * WIDTH * y) / z).toFixed(1)}`).join(" ");
    shapes.push({ points, fill, opacity, depth: seen.reduce((sum, p) => sum + p[2], 0) / seen.length + bias });
  };

  add([[-13, -14.5, 0], [13, -14.5, 0], [13, 10, 0], [-13, 10, 0]], "floor", 300);
  add([[-13, 10, 0], [13, 10, 0], [13, 10, 6], [-13, 10, 6]], "walls", 200);
  add([[13, -14, 0], [13, 10, 0], [13, 10, 6], [13, -14, 6]], "walls", 199, 0.85);
  for (const x of [-9.5, -5.5, 5.5, 9.5]) add([[x - 1.1, 9.9, 1], [x + 1.1, 9.9, 1], [x + 1.1, 9.9, 4.8], [x - 1.1, 9.9, 4.8]], "window", 150);
  add([[-0.9, -14, 0], [0.9, -14, 0], [0.9, 7, 0], [-0.9, 7, 0]], "carpet", 120);
  add([[-3.6, 7, 0.4], [3.6, 7, 0.4], [3.6, 9.6, 0.4], [-3.6, 9.6, 0.4]], "stage", 80);
  add([[-3.6, 7, 0], [3.6, 7, 0], [3.6, 7, 0.4], [-3.6, 7, 0.4]], "shadow", 79);

  for (let column = 0; column < 4; column += 1) {
    for (let row = 0; row < 3; row += 1) {
      const [x, y] = [(column - 1.5) * 5, -6.5 + row * 4.6];
      for (let seat = 0; seat < 8; seat += 1) {
        const angle = (seat * Math.PI) / 4;
        const [cx, cy] = [x + 1.75 * Math.cos(angle), y + 1.75 * Math.sin(angle)];
        const [u, v] = [-Math.sin(angle) * 0.3, Math.cos(angle) * 0.3];
        add([[cx - u, cy - v, 0.1], [cx + u, cy + v, 0.1], [cx + u, cy + v, 1.05], [cx - u, cy - v, 1.05]], "chairs");
      }
      const edge = Array.from({ length: 18 }, (_, k) => [x + 1.25 * Math.cos((k * Math.PI) / 9), y + 1.25 * Math.sin((k * Math.PI) / 9)]);
      edge.forEach(([px, py], k) => {
        const [qx, qy] = edge[(k + 17) % 18];
        add([[qx, qy, 0.1], [px, py, 0.1], [px, py, 0.8], [qx, qy, 0.8]], "cloths", 0.1, 0.8);
      });
      add(edge.map(([px, py]): Point => [px, py, 0.8]), "cloths", -0.3);
      add(Array.from({ length: 6 }, (_, k): Point => [x + 0.3 * Math.cos(k), y + 0.3 * Math.sin(k), 1]), "flowers", -0.6);
    }
  }
  return shapes.sort((a, b) => b.depth - a.depth).map(({ points, fill, opacity }) => ({ points, fill, opacity }));
}

let hall: Shape[] | undefined;
export const hallShapes = () => (hall ??= drawHall());
