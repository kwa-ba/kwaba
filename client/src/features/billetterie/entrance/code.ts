/** Address in the QR code: with an ordinary camera it opens a neutral page, without any name (R24). */
export const codeAddress = (origin: string, code: string) => `${origin}/e/${code}`;

/** Code read by the reception: ours is in an address; anything else is sent as it is and answered « unknown ». */
export function codeFrom(text: string): string {
  const found = /\/e\/([\w-]+)\/?(?:[?#].*)?$/.exec(text.trim());
  return (found ? found[1] : text.trim()).slice(0, 200);
}

/** Time during which the same code, still in front of the camera, is not read again. */
export const SAME_CODE_MS = 4000;
