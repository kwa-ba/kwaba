"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage, firstErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { deciderDocument, deposerDocument, lireDossier, lireFichierDocument } from "../api";
import { clesMobilite } from "../hooks";
import type { DocumentPartenaire, EtatPiece, ObjetDossier, TypeDocument } from "../types";
import Workflow from "./Workflow";

const ETATS: Record<EtatPiece, { libelle: string; ton: "gris" | "orange" | "vert" | "rouge" }> = {
  manquant: { libelle: "Manquante", ton: "gris" }, soumis: { libelle: "À contrôler", ton: "orange" },
  verifie: { libelle: "Vérifiée", ton: "vert" }, refuse: { libelle: "Refusée", ton: "rouge" },
  expire: { libelle: "Expirée", ton: "rouge" },
};
// What each document asks for (the server checks the rules: licence 3 years old, record of less than 3 months…)
// `rectoVerso`: a card with two sides, the back is sent with the front
const CHAMPS: Record<TypeDocument, { numero?: string; delivre?: string; validite?: boolean; rectoVerso?: boolean }> = {
  identite: { numero: "Numéro (facultatif)", validite: true, rectoVerso: true },
  permis: { numero: "Numéro (facultatif)", delivre: "Obtenu le (3 ans au moins, seule date exigée)", validite: true, rectoVerso: true },
  casier: { delivre: "Délivré le (moins de 3 mois)" },
  formation: { delivre: "Date de la formation Kwa-Ba" },
  carte_grise: { numero: "Numéro de la carte grise" },
  assurance: { numero: "Numéro de police (facultatif)", validite: true },
  visite_technique: { numero: "Numéro (facultatif)", validite: true },
  rccm: { numero: "Numéro RCCM" },
  passeport: { numero: "Numéro du passeport", validite: true },
};

type Formulaire = { numero: string; delivre_le: string; valide_jusqu_au: string; categories: string; pays: string; type: string; titulaire: string;
  lien_titulaire: string; vu: boolean; categorieD: boolean; recepisse: boolean; fichier: File | null; verso: File | null };
const VIDE: Formulaire = { numero: "", delivre_le: "", valide_jusqu_au: "", categories: "B", pays: "TG", type: "", titulaire: "",
  lien_titulaire: "", vu: false, categorieD: false, recepisse: false, fichier: null, verso: null };
const liste = (texte: string) => texte.split(/[,\s;]+/).map((x) => x.trim()).filter(Boolean);

/** Opens the file of a document in a new tab, read with the agent's token (never a public URL); the API logs it. */
export async function ouvrirDocument(d: DocumentPartenaire, face: "recto" | "verso" = "recto") {
  const onglet = window.open("", "_blank");
  try {
    const url = URL.createObjectURL(await lireFichierDocument(d.id, face));
    if (onglet) onglet.location.href = url;
    else window.location.href = url;
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (err) {
    onglet?.close();
    const donnees = (err as { response?: { data?: unknown } }).response?.data;
    const message = donnees instanceof Blob ? firstErrorMessage(await donnees.text().then(JSON.parse).catch(() => null)) : undefined;
    toast.error(message ?? apiErrorMessage(err, "Fichier introuvable."));
  }
}

/** One side of a document: photographed on the spot or chosen as a file (PDF, JPEG, PNG or WebP). */
function ChoixFichier({ face, fichier, erreur, onChange }: { face: string; fichier: File | null; erreur?: string; onChange: (f: File | null) => void }) {
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-3">
        <label className="px-3 py-2 rounded-xl border border-primary text-primary text-xs font-bold cursor-pointer">
          Photographier {face}
          <input type="file" accept="image/*" capture="environment" className="sr-only" onChange={(e) => onChange(e.target.files?.[0] ?? null)} />
        </label>
        <input type="file" aria-label={`Ou choisir ${face} (PDF ou photo)`} accept="application/pdf,image/jpeg,image/png,image/webp" className="text-xs"
          onChange={(e) => onChange(e.target.files?.[0] ?? null)} />
      </div>
      {fichier && <p className="text-xs text-muted">{fichier.name}</p>}
      {erreur && <p role="alert" className="text-xs text-red-600">{erreur}</p>}
    </div>
  );
}

function details(d: DocumentPartenaire) {
  const morceaux = [
    d.numero && `n° ${d.numero}`,
    d.delivre_le && `du ${formatDate(d.delivre_le)}`,
    d.valide_jusqu_au && `valide jusqu'au ${formatDate(d.valide_jusqu_au)}`,
    d.meta.categories?.length && `catégories ${d.meta.categories.join(", ")}`,
    d.meta.pays?.length && `pays ${d.meta.pays.join(", ")}`,
    d.meta.titulaire && `titulaire ${d.meta.titulaire}`,
    d.meta.lien_titulaire && `lien : ${d.meta.lien_titulaire}`,
    d.meta.vu_en_original && "vu en original",
    d.meta.categorie_d_vue && "catégorie D vue",
    d.meta.recepisse && "récépissé (original sous 30 jours)",
  ];
  return morceaux.filter(Boolean).join(" · ");
}

/** The record of a mobility partner (driver, vehicle, owner): each required document with its state, the other
 * requirements, and the team's actions (deposit or replace, view the file, check or refuse). */
export default function Dossier({ objet, id }: { objet: ObjetDossier; id: number }) {
  const queryClient = useQueryClient();
  const cle = [...clesMobilite.admin, "dossier", objet, id];
  const { data, isLoading } = useQuery({ queryKey: cle, queryFn: () => lireDossier(objet, id) });
  const [depot, setDepot] = useState<TypeDocument | null>(null);
  const [form, setForm] = useState<Formulaire>(VIDE);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);

  const rafraichir = () => {
    queryClient.invalidateQueries({ queryKey: cle });
    queryClient.invalidateQueries({ queryKey: [...clesMobilite.admin, "a-controler"] });
    // The partner lists show the summary of the record
    queryClient.invalidateQueries({ queryKey: ["admin", "transferts"] });
    queryClient.invalidateQueries({ queryKey: ["admin", "location"] });
  };

  const deposer = async (type: TypeDocument) => {
    setEnvoi(true);
    setErreurs({});
    const corps = new FormData();
    corps.append("type", type);
    for (const champ of ["numero", "delivre_le", "valide_jusqu_au"] as const) if (form[champ]) corps.append(champ, form[champ]);
    const meta = type === "permis" ? { categories: liste(form.categories), categorie_d_vue: form.categorieD }
      : type === "casier" ? { recepisse: form.recepisse }
      : type === "assurance" ? { pays: liste(form.pays), type: form.type, passagers: true }
        : type === "carte_grise" ? { titulaire: form.titulaire, lien_titulaire: form.lien_titulaire } : {};
    // F-11: the agent photographs the document during the visit and ticks « vu en original »
    corps.append("meta", JSON.stringify({ ...meta, vu_en_original: form.vu }));
    if (form.fichier) corps.append("fichier", form.fichier);
    if (form.verso && CHAMPS[type].rectoVerso) corps.append("fichier_verso", form.verso);
    try {
      await deposerDocument(objet, id, corps);
      toast.success("Pièce déposée : à contrôler.");
      setDepot(null);
      rafraichir();
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  const decider = async (d: DocumentPartenaire, decision: "verifie" | "refuse") => {
    let motif = "";
    if (decision === "refuse") {
      motif = window.prompt(`Pourquoi refuser « ${d.libelle} » ? Le partenaire lira ce motif.`) ?? "";
      if (!motif) return;
    }
    try {
      await deciderDocument(d.id, decision, motif);
      toast.success(decision === "verifie" ? "Pièce vérifiée : le fichier est supprimé, le résultat est gardé." : "Pièce refusée.");
      rafraichir();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Décision refusée."));
    }
  };

  if (isLoading || !data) return <div className="h-24 skeleton rounded-2xl" />;
  return (
    <div className="space-y-3">
    <Workflow objet={objet} id={id} />
    <section className="rounded-2xl border border-gray-100 p-3 space-y-3" aria-label="Dossier du partenaire">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-bold text-dark uppercase tracking-wide">Dossier</p>
        <Pill ton={data.complet ? "vert" : "orange"}>{data.complet ? "Complet" : `${data.manquants.length} à compléter`}</Pill>
      </div>
      <ul className="divide-y divide-gray-50 text-sm">
        {data.pieces.map((p) => (
          <li key={p.type} className="py-2 space-y-1">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-dark">{p.libelle}</span>
              <Pill ton={ETATS[p.etat].ton}>{ETATS[p.etat].libelle}</Pill>
            </div>
            {p.document && <p className="text-xs text-muted">{details(p.document)}</p>}
            {p.document?.statut === "refuse" && <p className="text-xs text-red-700">Refusée : {p.document.motif_refus}</p>}
            <div className="flex flex-wrap gap-2">
              {p.document?.fichier && <button type="button" onClick={() => ouvrirDocument(p.document!)} className="text-xs font-semibold text-brand">{p.document.fichier_verso ? "Voir le recto" : "Voir le fichier"}</button>}
              {p.document?.fichier_verso && <button type="button" onClick={() => ouvrirDocument(p.document!, "verso")} className="text-xs font-semibold text-brand">Voir le verso</button>}
              {p.document?.statut === "soumis" && p.etat !== "expire" && (
                <>
                  <button type="button" onClick={() => decider(p.document!, "verifie")} className="text-xs font-semibold text-green-700">Vérifier (conforme à l&apos;original)</button>
                  <button type="button" onClick={() => decider(p.document!, "refuse")} className="text-xs font-semibold text-red-700">Refuser</button>
                </>
              )}
              <button type="button" onClick={() => { setDepot(depot === p.type ? null : p.type); setForm(VIDE); setErreurs({}); }} className="text-xs font-semibold text-gray-700">
                {p.document ? "Remplacer" : "Déposer"}
              </button>
            </div>
            {depot === p.type && (
              <div className="grid grid-cols-2 gap-2 pt-1">
                {erreurs.detail && <p role="alert" className="col-span-2 text-xs text-red-700">{erreurs.detail}</p>}
                {CHAMPS[p.type].numero && <Champ label={CHAMPS[p.type].numero!} erreur={erreurs.numero}><Saisie value={form.numero} onChange={(e) => setForm({ ...form, numero: e.target.value })} /></Champ>}
                {CHAMPS[p.type].delivre && <Champ label={CHAMPS[p.type].delivre!} erreur={erreurs.delivre_le}><Saisie type="date" value={form.delivre_le} onChange={(e) => setForm({ ...form, delivre_le: e.target.value })} /></Champ>}
                {CHAMPS[p.type].validite && <Champ label="Valide jusqu'au" erreur={erreurs.valide_jusqu_au}><Saisie type="date" value={form.valide_jusqu_au} onChange={(e) => setForm({ ...form, valide_jusqu_au: e.target.value })} /></Champ>}
                {p.type === "permis" && (
                  <>
                    <Champ label="Catégories (facultatif : B, D…)" erreur={erreurs.meta}><Saisie value={form.categories} onChange={(e) => setForm({ ...form, categories: e.target.value })} /></Champ>
                    <label className="flex items-center gap-2 text-xs col-span-2">
                      <input type="checkbox" checked={form.categorieD} onChange={(e) => setForm({ ...form, categorieD: e.target.checked })} className="accent-primary w-4 h-4" />
                      Catégorie D vue (minibus de plus de 8 passagers)
                    </label>
                  </>
                )}
                {p.type === "casier" && (
                  <label className="flex items-center gap-2 text-xs col-span-2">
                    <input type="checkbox" checked={form.recepisse} onChange={(e) => setForm({ ...form, recepisse: e.target.checked })} className="accent-primary w-4 h-4" />
                    Récépissé de demande (l&apos;original est attendu sous 30 jours ; relance automatique)
                  </label>
                )}
                {p.type === "assurance" && (
                  <>
                    <Champ label="Type de couverture"><Saisie value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} placeholder="Tous risques" /></Champ>
                    <Champ label="Pays couverts (TG, BJ…)" erreur={erreurs.meta}><Saisie value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value })} /></Champ>
                  </>
                )}
                {p.type === "carte_grise" && (
                  <>
                    <Champ label="Titulaire" erreur={erreurs.meta}><Saisie value={form.titulaire} onChange={(e) => setForm({ ...form, titulaire: e.target.value })} /></Champ>
                    <Champ label="Lien avec le titulaire (s'il n'est pas le propriétaire)"><Saisie value={form.lien_titulaire} onChange={(e) => setForm({ ...form, lien_titulaire: e.target.value })} placeholder="Frère, conjoint, société…" /></Champ>
                  </>
                )}
                <div className="col-span-2 space-y-1.5">
                  {CHAMPS[p.type].rectoVerso ? (
                    <>
                      <p className="text-xs font-semibold text-dark">Recto</p>
                      <ChoixFichier face="le recto" fichier={form.fichier} erreur={erreurs.fichier} onChange={(fichier) => setForm({ ...form, fichier })} />
                      <p className="text-xs font-semibold text-dark">Verso</p>
                      <ChoixFichier face="le verso" fichier={form.verso} erreur={erreurs.fichier_verso} onChange={(verso) => setForm({ ...form, verso })} />
                    </>
                  ) : (
                    <ChoixFichier face="la pièce" fichier={form.fichier} erreur={erreurs.fichier} onChange={(fichier) => setForm({ ...form, fichier })} />
                  )}
                  <p className="text-xs text-muted">PDF, JPEG, PNG ou WebP, 10 Mo au plus par fichier.</p>
                  <p className="text-xs text-muted">Envoyée directement, jamais gardée dans la galerie du téléphone ; supprimée après la vérification.</p>
                  <label className="flex items-center gap-2 text-xs font-semibold text-dark">
                    <input type="checkbox" checked={form.vu} onChange={(e) => setForm({ ...form, vu: e.target.checked })} className="accent-primary w-4 h-4" />
                    Vu en original
                  </label>
                </div>
                <button type="button" disabled={envoi} onClick={() => deposer(p.type)} className="col-span-2 px-3 py-2 rounded-xl bg-primary text-white text-xs font-bold disabled:opacity-50">
                  {envoi ? "Envoi…" : "Déposer la pièce"}
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {Object.keys(data.autres).length > 0 && (
        <ul className="text-xs space-y-1">
          {Object.entries(data.autres).map(([libelle, ok]) => (
            <li key={libelle} className={ok ? "text-green-700" : "text-orange-700"}>{ok ? "✓" : "✗"} {libelle}</li>
          ))}
        </ul>
      )}
      {data.avertissements?.map((a) => <p key={a} className="text-xs text-amber-900 bg-amber-50 rounded-xl px-3 py-2">⚠ {a}</p>)}
      <p className="text-xs text-muted">Le fichier est supprimé dès la vérification ou le refus : seuls le numéro, les dates et le résultat sont gardés. Chaque consultation est journalisée.</p>
    </section>
    </div>
  );
}
