import {
  AmbientLight, BackSide, CanvasTexture, Color, DirectionalLight, DoubleSide, ExtrudeGeometry, Group, Mesh, MeshBasicMaterial,
  MeshPhysicalMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, Shape, ShapeGeometry,
  SRGBColorSpace, WebGLRenderer, type BufferGeometry, type Material,
} from "three";
import { FACE, restingAngle } from "./faces";

const { PI } = Math;
const VIEW = 32;
const THICKNESS = 0.07;
const WIDTH = 3;
const UNIT = WIDTH / FACE.width;
const HEIGHT = FACE.height * UNIT;

/** Rounded corners, and a notch on each side of the tear line. */
function outline(): Shape {
  const [x, y, r, n] = [WIDTH / 2, HEIGHT / 2, FACE.corner * UNIT, FACE.notch * UNIT];
  const tear = y - FACE.tear * UNIT;
  const shape = new Shape();
  shape.moveTo(-x + r, -y);
  shape.lineTo(x - r, -y);
  shape.absarc(x - r, -y + r, r, -PI / 2, 0);
  shape.lineTo(x, tear - n);
  shape.absarc(x, tear, n, -PI / 2, PI / 2, true);
  shape.lineTo(x, y - r);
  shape.absarc(x - r, y - r, r, 0, PI / 2);
  shape.lineTo(-x + r, y);
  shape.absarc(-x + r, y - r, r, PI / 2, PI);
  shape.lineTo(-x, tear + n);
  shape.absarc(-x, tear, n, PI / 2, -PI / 2, true);
  shape.lineTo(-x, -y + r);
  shape.absarc(-x + r, -y + r, r, PI, PI * 1.5);
  return shape;
}

/** Flat side of the ticket, its drawing stretched over it; mirrored for the back, seen from behind. */
function side(shape: Shape, mirrored: boolean): BufferGeometry {
  const geometry = new ShapeGeometry(shape, 24);
  const { position, uv } = geometry.attributes;
  for (let i = 0; i < position.count; i++) {
    const across = (position.getX(i) + WIDTH / 2) / WIDTH;
    uv.setXY(i, mirrored ? 1 - across : across, (position.getY(i) + HEIGHT / 2) / HEIGHT);
  }
  return geometry;
}

/** Three lamps in a dark room, only seen as reflections in the varnish. */
function studio(renderer: WebGLRenderer) {
  const room = new Scene();
  room.background = new Color("#0c211e");
  const lamps = [[0, 6, 2, 7, 2, 7], [-6, 1, 3, 1.2, 7, 5], [6, -1, 3, 1.2, 6, 4]].map(([x, y, z, w, h, power]) => {
    const lamp = new Mesh(new PlaneGeometry(w, h), new MeshBasicMaterial({ color: new Color(power, power, power), side: DoubleSide }));
    lamp.position.set(x, y, z);
    lamp.lookAt(0, 0, 0);
    room.add(lamp);
    return lamp;
  });
  const generator = new PMREMGenerator(renderer);
  const target = generator.fromScene(room, 0.03);
  generator.dispose();
  lamps.forEach((lamp) => { lamp.geometry.dispose(); lamp.material.dispose(); });
  return target;
}

export interface MountedTicket { flip: () => void; dispose: () => void }

/** Draws the ticket in `box`: it turns with the finger and always comes back to one of its sides. Throws without WebGL. */
export function mountTicket(box: HTMLElement, faces: { front: HTMLCanvasElement; back: HTMLCanvasElement }, edge: string): MountedTicket {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const canvas = renderer.domElement;
  canvas.style.cssText = "display:block;width:100%;height:100%";
  box.append(canvas);

  const scene = new Scene();
  const camera = new PerspectiveCamera(VIEW, 1, 0.1, 50);
  const reflections = studio(renderer);
  scene.environment = reflections.texture;
  const sun = new DirectionalLight("#fff", 1.6);
  sun.position.set(1, 2, 5);
  scene.add(new AmbientLight("#fff", 1.5), sun);

  const shape = outline();
  const textures = [faces.front, faces.back].map((drawing) => {
    const texture = new CanvasTexture(drawing);
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return texture;
  });
  const varnish = { roughness: 0.45, clearcoat: 0.6, clearcoatRoughness: 0.12, envMapIntensity: 0.3 };
  const front = new Mesh<BufferGeometry, Material>(side(shape, false), new MeshPhysicalMaterial({ ...varnish, map: textures[0] }));
  const back = new Mesh<BufferGeometry, Material>(side(shape, true), new MeshPhysicalMaterial({ ...varnish, map: textures[1], side: BackSide }));
  const body = new Mesh<BufferGeometry, Material>(
    new ExtrudeGeometry(shape, { depth: THICKNESS, bevelEnabled: false, curveSegments: 24 }),
    new MeshStandardMaterial({ color: edge, roughness: 0.3, metalness: 0.6 }),
  );
  front.position.z = THICKNESS / 2 + 0.004;
  back.position.z = -THICKNESS / 2 - 0.004;
  body.position.z = -THICKNESS / 2;
  const ticket = new Group();
  ticket.add(front, back, body);
  scene.add(ticket);

  const resize = () => {
    const { clientWidth, clientHeight } = box;
    if (!clientWidth || !clientHeight) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    const half = Math.tan((VIEW / 2) * (PI / 180));
    camera.position.z = Math.max((HEIGHT / 2 + 0.25) / half, (WIDTH / 2 + 0.3) / half / camera.aspect);
    camera.updateProjectionMatrix();
  };
  const sizes = new ResizeObserver(resize);
  sizes.observe(box);
  resize();

  // It makes one turn on arrival, then sways; still for those who ask for less motion
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const angle = { now: still ? 0 : -2.6, goal: 0 };
  const tilt = { now: 0, goal: 0.05 };
  let held: { x: number; y: number } | null = null;
  let speed = 0;
  let last = 0;

  const events = new AbortController();
  const on = <K extends keyof HTMLElementEventMap>(name: K, handler: (event: HTMLElementEventMap[K]) => void) =>
    canvas.addEventListener(name, handler, { signal: events.signal });
  canvas.style.touchAction = "none";
  canvas.style.cursor = "grab";
  on("pointerdown", (event) => {
    held = { x: event.clientX, y: event.clientY };
    speed = 0;
    canvas.setPointerCapture(event.pointerId);
  });
  on("pointermove", (event) => {
    if (!held) return;
    speed = (event.clientX - held.x) * 0.011;
    angle.goal += speed;
    angle.now += speed;
    tilt.goal = Math.max(-0.6, Math.min(0.6, tilt.goal + (event.clientY - held.y) * 0.006));
    held = { x: event.clientX, y: event.clientY };
  });
  const release = () => {
    if (!held) return;
    held = null;
    angle.goal = restingAngle(angle.now, speed);
    tilt.goal = 0.05;
  };
  on("pointerup", release);
  on("pointercancel", release);

  renderer.setAnimationLoop((time) => {
    const step = Math.min(0.05, (time - last) / 1000);
    last = time;
    const part = 1 - Math.exp(-step * (held ? 18 : 3.6));
    angle.now += (angle.goal - angle.now) * part;
    tilt.now += (tilt.goal - tilt.now) * part;
    const sway = still || held ? 0 : 1;
    ticket.rotation.set(tilt.now + sway * Math.sin(time / 1700) * 0.05, angle.now + sway * Math.sin(time / 1300) * 0.16, 0);
    ticket.position.y = sway * Math.sin(time / 1500) * 0.04;
    renderer.render(scene, camera);
  });

  return {
    flip: () => { angle.goal += PI; },
    dispose: () => {
      renderer.setAnimationLoop(null);
      events.abort();
      sizes.disconnect();
      for (const mesh of [front, back, body]) { mesh.geometry.dispose(); mesh.material.dispose(); }
      textures.forEach((texture) => texture.dispose());
      reflections.dispose();
      renderer.dispose();
      // Browsers only keep a few 3D contexts: given back at once
      renderer.forceContextLoss();
      canvas.remove();
    },
  };
}
