const hex = (bytes: Uint8Array) => Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");

/**
 * Value drawn for one Google or Apple sign-in (ADR-089). The provider writes `nonce` in its token, the API asks for
 * `secret`: a stolen token is worth nothing without this page. The prefix tells the API that the site asked for it.
 */
export async function drawNonce(): Promise<{ secret: string; nonce: string }> {
  const secret = hex(crypto.getRandomValues(new Uint8Array(32)));
  const print = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(secret));
  return { secret, nonce: `kwaba.${hex(new Uint8Array(print))}` };
}
