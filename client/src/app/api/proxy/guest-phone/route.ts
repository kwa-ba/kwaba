import { randomBytes } from "node:crypto";
import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import { refusOrigine } from "@/lib/proxy";

const NAME = "kwaba_guest_phone";
const DURATION_S = 60 * 60 * 24 * 400;

/**
 * Key of this phone for the invitation cards (ADR-075). In a cookie set by the server: Safari erases what a page
 * stores by itself after seven days without a visit, and the guest would lose the QR code before the day of the event.
 * Only for the site's own pages: another site could otherwise replace the key, and the guest would lose the card.
 * Under /api/proxy/: nginx sends the rest of /api/ to the API server.
 */
export async function POST(req: Request) {
  const refus = refusOrigine(req);
  if (refus) return refus;
  const store = await cookies();
  const known = store.get(NAME)?.value ?? "";
  const phone = /^[0-9a-f]{64}$/.test(known) ? known : randomBytes(32).toString("hex");
  store.set(NAME, phone, { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "strict", path: "/api/proxy/guest-phone", maxAge: DURATION_S });
  return NextResponse.json({ phone }, { headers: { "Cache-Control": "no-store" } });
}
