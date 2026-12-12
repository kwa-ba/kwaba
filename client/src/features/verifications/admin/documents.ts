import { toast } from "sonner";
import { apiErrorMessage, firstErrorMessage } from "@/lib/api";
import { lireFichierPiece, readCheckFile } from "../api";

/** Opens a protected file: read with the agent's token (never a public URL), shown in a new tab. */
async function ouvrirFichier(lire: () => Promise<Blob>) {
  const onglet = window.open("", "_blank");
  try {
    const url = URL.createObjectURL(await lire());
    if (onglet) onglet.location.href = url;
    else window.location.href = url;
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (err) {
    onglet?.close();
    // Asked for as a file: the API's message arrives as a Blob too
    const donnees = (err as { response?: { data?: unknown } }).response?.data;
    const message = donnees instanceof Blob ? firstErrorMessage(await donnees.text().then(JSON.parse).catch(() => null)) : undefined;
    toast.error(message ?? apiErrorMessage(err, "Document introuvable."));
  }
}

/** The host's identity document. */
export function ouvrirPiece(hoteId: string) {
  return ouvrirFichier(() => lireFichierPiece(hoteId));
}

/** A document a product asks the agent to check (village letter of Kwa-Ba Évasion…). */
export function ouvrirDocumentControle(path: string) {
  return ouvrirFichier(() => readCheckFile(path));
}
