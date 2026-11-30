"use client";

import { creerLoueur, modifierLoueur } from "../api";
import { clesLocations, useCategoriesAdmin, useLieuxAdmin, useLoueursAdmin } from "../hooks";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { cn, formatDate } from "@/lib/utils";
import { useConfigPaiement } from "@/features/paiements";
import AdminTable, { ActionButton, Pill, type Colonne } from "@/components/backoffice/AdminTable";
import Panneau, { Champ, Interrupteur, LIBELLE_ADMIN, Liste, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import PhoneInput, { useErreurTelephone } from "@/components/ui/PhoneInput";
import { PAYS_PAR_DEFAUT } from "@/lib/telephone/countries";
import { composerTelephone, decomposerTelephone, estCodePays } from "@/lib/telephone/telephone";
import type { Loueur } from "@/types/api/admin";
import { DossierPartenaire } from "@/features/mobilite";

type Formulaire = Omit<Loueur, "id" | "nb_locations" | "nb_vehicules" | "commission_pourcent" | "fondateur_debut" | "fondateur_fin"
  | "compte" | "compte_email" | "aussi_chauffeur" | "dossier" | "consentement_donnees_le" | "consentement_donnees_version"> & {
  fondateur_debut: string; fondateur_fin: string;
  /** Email of the owner's Kwa-Ba account (empty: not linked) */
  compte_email: string;
};
const VIDE: Formulaire = { nom: "", contact: "", telephone: "", email: "", compte_email: "", categories: [], lieux: [], actif: true,
  fondateur_debut: "", fondateur_fin: "", pays_versement: "TG", operateur_versement: "", numero_versement: "",
  type_partenaire: "particulier", rccm: "", nif: "", representant: "", titulaire_mobile_money: "", consentement: false };

/** Checkboxes as chips (categories, places). */
function Choix<T extends { id: number; nom: string }>({ label, elements, valeur, onChange, erreur }: {
  label: string; elements: T[]; valeur: number[]; onChange: (v: number[]) => void; erreur?: string;
}) {
  return (
    <fieldset>
      <legend className="block text-xs font-bold text-dark uppercase tracking-wide mb-1.5">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {elements.map((e) => {
          const actif = valeur.includes(e.id);
          return (
            <button key={e.id} type="button" aria-pressed={actif} onClick={() => onChange(actif ? valeur.filter((x) => x !== e.id) : [...valeur, e.id])}
              className={cn("relative zone-tactile px-3 py-1.5 rounded-full text-sm border", actif ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200")}>
              {e.nom}
            </button>
          );
        })}
      </div>
      {erreur && <p role="alert" className="text-xs text-red-600 mt-1">{erreur}</p>}
    </fieldset>
  );
}

/** Partner vehicle owners (individuals or agencies), paid after each rental minus the commission. */
export default function Loueurs() {
  const queryClient = useQueryClient();
  const { data: config } = useConfigPaiement();
  const { data, isLoading, isError, refetch } = useLoueursAdmin();
  const { data: categories = [] } = useCategoriesAdmin();
  const { data: lieux = [] } = useLieuxAdmin();
  const [edition, setEdition] = useState<Loueur | "nouveau" | null>(null);
  const [form, setForm] = useState<Formulaire>(VIDE);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const pays = config?.pays ?? [];
  const operateurs = pays.find((p) => p.code === form.pays_versement)?.operateurs ?? [];
  const erreurTelephone = useErreurTelephone();
  const paysVersement = estCodePays(form.pays_versement) ? form.pays_versement : PAYS_PAR_DEFAUT;

  const ouvrir = (l: Loueur | "nouveau") => {
    setEdition(l);
    if (l === "nouveau") setForm({ ...VIDE, operateur_versement: "" });
    else {
      const { compte, aussi_chauffeur: _a, id: _i, nb_locations: _n, nb_vehicules: _v, commission_pourcent: _c, dossier: _d,
        consentement_donnees_le: _cl, consentement_donnees_version: _cv, ...reste } = l;
      setForm({ ...reste, compte_email: compte?.email ?? "", fondateur_debut: l.fondateur_debut ?? "", fondateur_fin: l.fondateur_fin ?? "",
        consentement: false });
    }
    setErreurs({});
  };

  const enregistrer = async () => {
    const invalide = erreurTelephone(form.telephone);
    const versementInvalide = erreurTelephone(composerTelephone(form.pays_versement, form.numero_versement), paysVersement);
    if (invalide || versementInvalide) {
      setErreurs({ ...(invalide && { telephone: invalide }), ...(versementInvalide && { numero_versement: versementInvalide }) });
      return;
    }
    setEnvoi(true);
    const corps = { ...form, fondateur_debut: form.fondateur_debut || null, fondateur_fin: form.fondateur_fin || null };
    try {
      if (edition === "nouveau") await creerLoueur(corps);
      else if (edition) await modifierLoueur(edition.id, corps);
      toast.success("Propriétaire enregistré");
      setEdition(null);
      queryClient.invalidateQueries({ queryKey: clesLocations.admin });
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  const nomsDe = <T extends { id: number; nom: string }>(ids: number[], liste: T[]) => liste.filter((x) => ids.includes(x.id)).map((x) => x.nom).join(", ") || "-";
  const colonnes: Colonne<Loueur>[] = [
    { titre: "Propriétaire", masquerMobile: true, cellule: (l) => <div><p className="font-semibold text-dark">{l.nom}{l.aussi_chauffeur && <> <Pill ton="bleu">Aussi chauffeur</Pill></>}</p><p className="text-xs text-muted">{l.contact} · {l.telephone}{l.compte && ` · compte ${l.compte.email}`}</p></div> },
    { titre: "Véhicules", cellule: (l) => <span className="tabular-nums">{l.nb_vehicules}</span> },
    { titre: "Dossier", cellule: (l) => l.dossier && <Pill ton={l.dossier.complet ? "vert" : "orange"}>{l.dossier.complet ? "Complet" : `${l.dossier.manquants.length} à compléter`}</Pill> },
    { titre: "Commission", cellule: (l) => <span className="text-xs whitespace-nowrap">{l.commission_pourcent ?? "-"} %{l.fondateur_fin ? ` · fondateur jusqu'au ${formatDate(l.fondateur_fin)}` : ""}</span> },
    { titre: "Lieux", cellule: (l) => <span className="text-xs">{l.lieux.length ? nomsDe(l.lieux, lieux) : "Aéroport de Lomé (par défaut)"}</span> },
    { titre: "Locations", cellule: (l) => <span className="tabular-nums">{l.nb_locations}</span> },
    { titre: "Statut", cellule: (l) => <Pill ton={l.actif ? "vert" : "gris"}>{l.actif ? "Actif" : "Désactivé"}</Pill> },
  ];

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center gap-3">
        <p className="text-sm text-muted">
          Propriétaires (particuliers ou agences), payés par Mobile Money après chaque location, moins la commission : 15 %, 10 %
          pendant le Programme Fondateurs (20 premiers, 6 mois), 12 % après 20 locations sans incident.
        </p>
        <button onClick={() => ouvrir("nouveau")} className="shrink-0 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Nouveau propriétaire</button>
      </div>
      <AdminTable colonnes={colonnes} lignes={data} cle={(l) => String(l.id)} titreMobile={(l) => colonnes[0].cellule(l)}
        actions={(l) => <ActionButton onClick={() => ouvrir(l)}>Modifier</ActionButton>}
        chargement={isLoading} erreur={isError} onReessayer={refetch} />

      <Panneau ouvert={!!edition} titre={edition === "nouveau" ? "Nouveau propriétaire" : "Modifier le propriétaire"} onFermer={() => setEdition(null)} onValider={enregistrer} envoi={envoi}>
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        <Champ label="Nom du propriétaire ou de l'agence" erreur={erreurs.nom}><Saisie value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Champ>
        <div className="grid grid-cols-2 gap-3">
          <Champ label="Contact" erreur={erreurs.contact}><Saisie value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} required /></Champ>
          <PhoneInput label="Téléphone" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" required
            value={form.telephone} onChange={(telephone) => setForm({ ...form, telephone })} error={erreurs.telephone} />
        </div>
        <Champ label="Email (facultatif)" aide="Reçoit le détail des locations attribuées" erreur={erreurs.email}>
          <Saisie type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </Champ>
        <div className="grid grid-cols-2 gap-3">
          <Champ label="Type" erreur={erreurs.type_partenaire}>
            <Liste value={form.type_partenaire ?? "particulier"} onChange={(e) => setForm({ ...form, type_partenaire: e.target.value as Formulaire["type_partenaire"] })}
              options={[{ value: "particulier", label: "Particulier" }, { value: "entreprise", label: "Entreprise (agence)" }]} />
          </Champ>
          <Champ label="Titulaire du compte Mobile Money" erreur={erreurs.titulaire_mobile_money}>
            <Saisie value={form.titulaire_mobile_money ?? ""} onChange={(e) => setForm({ ...form, titulaire_mobile_money: e.target.value })} />
          </Champ>
          {form.type_partenaire === "entreprise" && (
            <>
              <Champ label="RCCM" erreur={erreurs.rccm}><Saisie value={form.rccm ?? ""} onChange={(e) => setForm({ ...form, rccm: e.target.value })} /></Champ>
              <Champ label="NIF" erreur={erreurs.nif}><Saisie value={form.nif ?? ""} onChange={(e) => setForm({ ...form, nif: e.target.value })} /></Champ>
              <Champ label="Représentant légal" erreur={erreurs.representant} className="col-span-2"><Saisie value={form.representant ?? ""} onChange={(e) => setForm({ ...form, representant: e.target.value })} /></Champ>
            </>
          )}
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="accent-primary w-4 h-4 mt-0.5" checked={!!form.consentement} onChange={(e) => setForm({ ...form, consentement: e.target.checked })} />
          <span>Le propriétaire consent au traitement de ses données personnelles (loi 2019-014)
            {edition && edition !== "nouveau" && edition.consentement_donnees_le && <span className="text-muted"> · déjà donné le {edition.consentement_donnees_le.slice(0, 10)}</span>}</span>
        </label>
        {edition && edition !== "nouveau" && <DossierPartenaire objet="proprietaire" id={edition.id} />}
        <Champ label="Compte Kwa-Ba (email du compte)" aide="Le même compte peut aussi être chauffeur partenaire : les rôles se cumulent" erreur={erreurs.compte_email}>
          <Saisie type="email" value={form.compte_email} onChange={(e) => setForm({ ...form, compte_email: e.target.value })} placeholder="Non lié" />
        </Champ>
        {form.categories.length > 0 && (
          <Choix label="Ancien catalogue (véhicules sans propriétaire)" elements={categories.filter((c) => !c.proprietaire)} valeur={form.categories}
            onChange={(v) => setForm({ ...form, categories: v })} erreur={erreurs.categories} />
        )}
        <Choix label="Lieux de remise" elements={lieux} valeur={form.lieux} onChange={(v) => setForm({ ...form, lieux: v })} erreur={erreurs.lieux} />
        <p className="text-xs font-bold text-dark uppercase tracking-wide pt-2">Programme Fondateurs (10 % pendant 6 mois)</p>
        <div className="grid grid-cols-2 gap-3">
          <Champ label="Début"><Saisie type="date" value={form.fondateur_debut} onChange={(e) => setForm({ ...form, fondateur_debut: e.target.value })} /></Champ>
          <Champ label="Fin" erreur={erreurs.fondateur_fin}><Saisie type="date" value={form.fondateur_fin} onChange={(e) => setForm({ ...form, fondateur_fin: e.target.value })} /></Champ>
        </div>
        <p className="text-xs font-bold text-dark uppercase tracking-wide pt-2">Versement Mobile Money</p>
        <div className="grid grid-cols-2 gap-3">
          <PhoneInput label="Numéro" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" required
            value={composerTelephone(form.pays_versement, form.numero_versement)}
            onChange={(v) => setForm((f) => ({ ...f, numero_versement: decomposerTelephone(v, paysVersement).numero }))}
            paysParDefaut={paysVersement} paysAutorises={pays.map((p) => p.code).filter(estCodePays)}
            onPaysChange={(iso) => setForm((f) => ({ ...f, pays_versement: iso, operateur_versement: "" }))}
            error={erreurs.numero_versement || erreurs.pays_versement} />
          <Champ label="Opérateur" erreur={erreurs.operateur_versement}><Liste value={form.operateur_versement} required
            onChange={(e) => setForm({ ...form, operateur_versement: e.target.value })}
            options={[{ value: "", label: "Choisir" }, ...operateurs.map((o) => ({ value: o.code, label: o.nom }))]} /></Champ>
        </div>
        <Interrupteur label="Actif (reçoit des locations)" checked={form.actif} onChange={(v) => setForm({ ...form, actif: v })} />
      </Panneau>
    </div>
  );
}
