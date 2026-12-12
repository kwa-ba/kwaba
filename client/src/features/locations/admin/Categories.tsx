"use client";

import { creerCategorie, lireRegles, modifierCategorie } from "../api";
import { clesLocations, useCategoriesAdmin, useLoueursAdmin } from "../hooks";
import { useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Car, Images } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { cn, formatDate, formatPrice, isoDate } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import Panneau, { Champ, Interrupteur, Liste, Saisie, Zone, erreursApi } from "@/components/backoffice/Panneau";
import PhotosVehicule, { envoyerPhotoVehicule, liberer, type FichierEnAttente } from "./PhotosVehicule";
import { DossierPartenaire, useGammes } from "@/features/mobilite";
import Indisponibilites from "./Indisponibilites";
import { PrixVehiculeTransfert } from "@/features/transferts";
import type { CategorieVehicule, PhotoVehicule } from "@/types/api/admin";

const BOITES = [["manuelle", "Manuelle"], ["automatique", "Automatique"]];
const CARBURANTS = [["essence", "Essence"], ["diesel", "Diesel"], ["hybride", "Hybride"], ["electrique", "Électrique"]];
const CAUTIONS = [["0", "Sans caution (badge « Sans caution »)"], ["1", "Une journée de location"], ["2", "Deux journées de location"]];
const opts = (l: string[][]) => l.map(([value, label]) => ({ value, label }));

type Texte = "prix_jour" | "places" | "bagages" | "ordre" | "annee" | "proprietaire" | "caution_jours" | "assurance_fin" | "visite_technique_fin"
  | "kilometrage" | "km_inclus_jour" | "premiere_circulation" | "franchise" | "visite_technique_rdv";
type Formulaire = Omit<CategorieVehicule, "id" | "photos" | "caution" | "gamme_libelle" | "proprietaire_nom" | "chauffeurs" | "dossier" | Texte> & Record<Texte, string>;
// Safety equipment of record C4 (T-H20)
const EQUIPEMENTS: [string, string][] = [["ceintures_arriere", "Ceintures arrière"], ["airbags", "Airbags"], ["siege_enfant", "Siège enfant"],
  ["trousse", "Trousse de secours"], ["extincteur", "Extincteur"], ["triangle", "Triangle"], ["roue", "Roue de secours"]];
const VIDE: Formulaire = {
  nom: "", gamme: "berline", exemple_modele: "", description: "", places: "5", bagages: "2", boite: "manuelle", carburant: "essence",
  climatisation: true, proprietaire: "", prix_jour: "", sans_chauffeur: true, avec_chauffeur: true, caution_jours: "0",
  immatriculation: "", annee: "", assurance_fin: "", visite_technique_fin: "", actif: false, ordre: "0",
  numero_chassis: "", premiere_circulation: "", couleur: "", kilometrage: "", equipements_securite: [], km_inclus_jour: "",
  sortie_territoire: false, zone_prise_en_charge: "", fumeur: false, animaux: false,
  franchise: "", assurance_autre_conducteur: false, assurance_chauffeur_passagers: false, visite_technique_rdv: "",
};
const versFormulaire = ({ gamme_libelle: _g, proprietaire_nom: _p, chauffeurs: _c, dossier: _d, ...c }: CategorieVehicule): Formulaire => ({
  ...c, places: String(c.places), bagages: String(c.bagages), ordre: String(c.ordre), caution_jours: String(c.caution_jours),
  prix_jour: c.prix_jour ? String(c.prix_jour) : "", proprietaire: c.proprietaire ? String(c.proprietaire) : "",
  annee: c.annee ? String(c.annee) : "", assurance_fin: c.assurance_fin ?? "", visite_technique_fin: c.visite_technique_fin ?? "",
  kilometrage: c.kilometrage != null ? String(c.kilometrage) : "", km_inclus_jour: c.km_inclus_jour != null ? String(c.km_inclus_jour) : "",
  premiere_circulation: c.premiere_circulation ?? "", franchise: c.franchise != null ? String(c.franchise) : "",
  visite_technique_rdv: c.visite_technique_rdv ?? "",
  assurance_autre_conducteur: !!c.assurance_autre_conducteur, assurance_chauffeur_passagers: !!c.assurance_chauffeur_passagers,
});

/** One level of the record (§2 bis): to register, to go online. */
function Niveau({ ton, titre, aide, children }: { ton: "vert" | "orange"; titre: string; aide: string; children: ReactNode }) {
  return (
    <section className={cn("rounded-2xl border p-3 space-y-3", ton === "vert" ? "border-green-200" : "border-amber-200")}>
      <div>
        <p className="text-xs font-bold uppercase tracking-wide text-dark flex items-center gap-2">
          <span aria-hidden className={cn("w-2.5 h-2.5 rounded-full", ton === "vert" ? "bg-green-600" : "bg-amber-500")} />{titre}
        </p>
        <p className="text-xs text-muted mt-0.5">{aide}</p>
      </div>
      {children}
    </section>
  );
}

/** An expired document removes the vehicle from the site (owner contract, art. 1). */
function expire(date: string | null) {
  return !!date && date < isoDate();
}

/** The vehicle records (T-H3: one per real vehicle, the range is an attribute): owner, price, deposit, options and
 * papers; filtered by range, owner and status. */
export default function Categories() {
  const queryClient = useQueryClient();
  const { data: toutes, isLoading } = useCategoriesAdmin();
  const { data: proprietaires } = useLoueursAdmin();
  const { data: gammes = [] } = useGammes();
  const { data: regles } = useQuery({ queryKey: [...clesLocations.admin, "regles"], queryFn: lireRegles });
  const [filtre, setFiltre] = useState({ gamme: "", proprietaire: "", statut: "" });
  const categories = toutes?.filter((c) => (!filtre.gamme || c.gamme === filtre.gamme)
    && (!filtre.proprietaire || (filtre.proprietaire === "aucun" ? c.proprietaire === null : String(c.proprietaire) === filtre.proprietaire))
    && (!filtre.statut || c.actif === (filtre.statut === "actif")));
  const [edition, setEdition] = useState<CategorieVehicule | "nouvelle" | null>(null);
  const [form, setForm] = useState<Formulaire>(VIDE);
  const [photos, setPhotos] = useState<PhotoVehicule[]>([]);
  const [enAttente, setEnAttente] = useState<FichierEnAttente[]>([]);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const champ = <K extends keyof Formulaire>(k: K) => (v: Formulaire[K]) => setForm((f) => ({ ...f, [k]: v }));
  const nomProprietaire = (id: number | null) => proprietaires?.find((p) => p.id === id)?.nom;
  const caution = Number(form.caution_jours) * (Number(form.prix_jour) || 0);
  const fourchette = regles?.fourchettes_prix?.[form.gamme];

  const ouvrir = (c: CategorieVehicule | "nouvelle") => {
    setEdition(c);
    setForm(c === "nouvelle" ? VIDE : versFormulaire(c));
    setPhotos(c === "nouvelle" ? [] : c.photos);
    liberer(enAttente);
    setEnAttente([]);
    setErreurs({});
  };

  const fermer = () => {
    liberer(enAttente);
    setEnAttente([]);
    setEdition(null);
  };

  // Photos added, removed or reordered: the vehicle list (thumbnails) follows
  const surPhotos = (liste: PhotoVehicule[]) => {
    setPhotos(liste);
    queryClient.invalidateQueries({ queryKey: [...clesLocations.admin, "categories"] });
  };

  const enregistrer = async () => {
    setEnvoi(true);
    setErreurs({});
    // Empty fields: null; photos have their own requests
    const champs = Object.fromEntries(Object.entries(form).filter(([k]) => k !== "id" && k !== "photos"));
    const corps = {
      ...champs, prix_jour: form.prix_jour || null, proprietaire: form.proprietaire ? Number(form.proprietaire) : null,
      caution_jours: Number(form.caution_jours), annee: form.annee ? Number(form.annee) : null,
      assurance_fin: form.assurance_fin || null, visite_technique_fin: form.visite_technique_fin || null,
      kilometrage: form.kilometrage ? Number(form.kilometrage) : null, km_inclus_jour: form.km_inclus_jour ? Number(form.km_inclus_jour) : null,
      premiere_circulation: form.premiere_circulation || null, franchise: form.franchise === "" ? null : Number(form.franchise),
      visite_technique_rdv: form.visite_technique_rdv || null,
    };
    try {
      if (edition === "nouvelle") {
        const creee = await creerCategorie(corps);
        // Photos chosen before the creation: sent now, one after the other
        const echecs: string[] = [];
        for (const f of enAttente) {
          try {
            await envoyerPhotoVehicule(creee.id, f.fichier);
          } catch (err) {
            echecs.push(`${f.fichier.name} : ${apiErrorMessage(err, "envoi impossible")}`);
          }
        }
        if (echecs.length) toast.error(`Véhicule créé, mais ${echecs.length} photo(s) non envoyée(s). ${echecs.join(" ; ")}`, { duration: 10000 });
      } else if (edition) {
        await modifierCategorie(edition.id, corps);
      }
      toast.success("Véhicule enregistré");
      fermer();
      queryClient.invalidateQueries({ queryKey: clesLocations.admin });
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center gap-3">
        <p className="text-sm text-muted">
          Chaque véhicule appartient à un propriétaire partenaire, qui fixe son prix par jour et sa caution. Le chauffeur est facturé
          à part (7 000 FCFA par jour). Un véhicule n&apos;est proposé qu&apos;actif, avec un prix et des papiers à jour.
        </p>
        <button onClick={() => ouvrir("nouvelle")} className="shrink-0 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Nouveau véhicule</button>
      </div>
      <div className="grid sm:grid-cols-3 gap-3 max-w-3xl" role="search" aria-label="Filtrer les véhicules">
        <Liste aria-label="Gamme" value={filtre.gamme} onChange={(e) => setFiltre({ ...filtre, gamme: e.target.value })}
          options={[{ value: "", label: "Toutes les gammes" }, ...gammes.map((g) => ({ value: g.code, label: g.nom }))]} />
        <Liste aria-label="Propriétaire" value={filtre.proprietaire} onChange={(e) => setFiltre({ ...filtre, proprietaire: e.target.value })}
          options={[{ value: "", label: "Tous les propriétaires" }, { value: "aucun", label: "Sans propriétaire" }, ...(proprietaires ?? []).map((p) => ({ value: String(p.id), label: p.nom }))]} />
        <Liste aria-label="Statut" value={filtre.statut} onChange={(e) => setFiltre({ ...filtre, statut: e.target.value })}
          options={[{ value: "", label: "Tous les statuts" }, { value: "actif", label: "Proposés" }, { value: "inactif", label: "Désactivés" }]} />
      </div>
      {isLoading ? <div className="h-40 skeleton rounded-2xl" /> : (
        <ul className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
          {categories?.map((c) => {
            const papiersExpires = expire(c.assurance_fin) || expire(c.visite_technique_fin);
            return (
              <li key={c.id}>
                <button type="button" onClick={() => ouvrir(c)} className="w-full text-left bg-surface rounded-2xl border border-gray-100 overflow-hidden hover:shadow-card transition-shadow">
                  <div className="relative h-32 bg-gray-100 flex items-center justify-center">
                    {c.photos[0]
                      // eslint-disable-next-line @next/next/no-img-element
                      ? <img src={c.photos[0].url} alt="" className="w-full h-full object-cover" />
                      : <Car size={36} className="text-gray-300" />}
                    {c.photos.length > 1 && (
                      <span className="absolute bottom-2 right-2 flex items-center gap-1 bg-black/60 text-white text-xs font-bold px-2 py-0.5 rounded-full">
                        <Images size={12} aria-hidden /> {c.photos.length}
                      </span>
                    )}
                  </div>
                  <div className="p-4">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-heading font-bold text-dark">{c.nom}</p>
                      <Pill ton={papiersExpires ? "rouge" : c.actif ? "vert" : "gris"}>{papiersExpires ? "Papiers expirés" : c.actif ? "Proposé" : "Désactivé"}</Pill>
                    </div>
                    <p className="text-xs text-muted mt-0.5">{c.gamme_libelle ?? c.gamme} · {c.exemple_modele || "-"} · {c.places} places · {nomProprietaire(c.proprietaire) ?? "sans propriétaire"}{c.immatriculation && ` · ${c.immatriculation}`}</p>
                    {!!c.chauffeurs?.length && <p className="text-xs text-muted">Conduit par {c.chauffeurs.join(", ")}</p>}
                    {c.dossier && !c.dossier.complet && <p className="text-xs text-orange-700">Dossier : {c.dossier.manquants.length} à compléter</p>}
                    <p className="text-sm text-dark mt-2 tabular-nums">
                      {c.prix_jour ? `${formatPrice(c.prix_jour)} / jour` : "Prix à renseigner"} · {c.caution ? `caution ${formatPrice(c.caution)}` : "sans caution"}
                    </p>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <Panneau ouvert={!!edition} titre={edition === "nouvelle" ? "Nouveau véhicule" : "Modifier le véhicule"} onFermer={fermer} onValider={enregistrer} envoi={envoi}>
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        <Niveau ton="vert" titre="Pour s'inscrire" aide="La gamme, la marque et le modèle, les places et une photo : le véhicule est enregistré « Inscrit ». Tout le reste peut venir plus tard.">
          <Champ label="Propriétaire" aide="Jamais montré au voyageur" erreur={erreurs.proprietaire}>
            <Liste value={form.proprietaire} onChange={(e) => champ("proprietaire")(e.target.value)}
              options={[{ value: "", label: "Choisir un propriétaire" }, ...(proprietaires ?? []).map((p) => ({ value: String(p.id), label: p.nom }))]} />
          </Champ>
          <div className="grid grid-cols-2 gap-3">
            <Champ label="Gamme" erreur={erreurs.gamme}><Liste value={form.gamme} onChange={(e) => champ("gamme")(e.target.value)} options={gammes.map((g) => ({ value: g.code, label: g.nom }))} /></Champ>
            <Champ label="Marque et modèle" erreur={erreurs.exemple_modele}><Saisie value={form.exemple_modele} onChange={(e) => champ("exemple_modele")(e.target.value)} placeholder="Toyota RAV4" /></Champ>
            <Champ label="Places" erreur={erreurs.places}><Saisie type="number" min={1} value={form.places} onChange={(e) => champ("places")(e.target.value)} required /></Champ>
            <Champ label="Nom affiché" aide="Vide : la marque et le modèle" erreur={erreurs.nom}><Saisie value={form.nom} onChange={(e) => champ("nom")(e.target.value)} maxLength={80} placeholder="Toyota RAV4 2019" /></Champ>
          </div>
          <Champ label="Photos du véhicule" aide="JPEG, PNG ou WebP, 400 px minimum ; la première est la photo principale. Une pour s'inscrire ; 4 pour la mise en ligne (avant, arrière, intérieur, un côté), 8 angles recommandés : indiquez l'angle de chaque photo.">
            <PhotosVehicule categorieId={edition && edition !== "nouvelle" ? edition.id : null} photos={photos} onPhotos={surPhotos}
              enAttente={enAttente} onEnAttente={setEnAttente} />
          </Champ>
        </Niveau>

        <Niveau ton="orange" titre="Pour être mis en ligne" aide="Le minimum légal et de sécurité, vérifié par l'agent lors de la visite (fiche C4, partie 1) ; la carte grise, l'assurance et la visite technique sont dans le dossier ci-dessous.">
          <div className="grid grid-cols-2 gap-3">
            <Champ label="Immatriculation" erreur={erreurs.immatriculation}><Saisie value={form.immatriculation} onChange={(e) => champ("immatriculation")(e.target.value)} maxLength={20} placeholder="TG 1234 AB" /></Champ>
            <Champ label="Prix par jour (FCFA)" erreur={erreurs.prix_jour}
              aide={fourchette ? `Prix du marché : ${formatPrice(fourchette[0])} à ${formatPrice(fourchette[1])} par jour (indication)` : "Fixé par le propriétaire, sans le chauffeur"}>
              <Saisie type="number" min={0} inputMode="numeric" value={form.prix_jour} onChange={(e) => champ("prix_jour")(e.target.value)} />
            </Champ>
            <Champ label="Assurance valable jusqu'au" aide={form.assurance_fin ? `Retiré du site après le ${formatDate(form.assurance_fin)}` : undefined}>
              <Saisie type="date" value={form.assurance_fin} onChange={(e) => champ("assurance_fin")(e.target.value)} />
            </Champ>
            <Champ label="Visite technique jusqu'au">
              <Saisie type="date" value={form.visite_technique_fin} onChange={(e) => champ("visite_technique_fin")(e.target.value)} />
            </Champ>
            <Champ label="Rendez-vous de la nouvelle visite" aide="Visite expirée : en ligne 7 jours de plus avec une date de rendez-vous, sinon retiré tout de suite">
              <Saisie type="date" value={form.visite_technique_rdv} onChange={(e) => champ("visite_technique_rdv")(e.target.value)} />
            </Champ>
          </div>
          <Interrupteur label="Climatisation" checked={form.climatisation} onChange={champ("climatisation")} />
          <Interrupteur label="Proposé sans chauffeur (le voyageur conduit)" checked={form.sans_chauffeur} onChange={champ("sans_chauffeur")} />
          {form.sans_chauffeur && (
            <div className="rounded-xl bg-light-muted p-3 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Champ label="Caution" aide={`Soit ${formatPrice(caution)} avant plafond (Finance → Paramètres), payée en ligne`}>
                  <Liste value={form.caution_jours} onChange={(e) => champ("caution_jours")(e.target.value)} options={opts(CAUTIONS)} />
                </Champ>
                <Champ label="Franchise à la charge du conducteur (FCFA)" aide="Obligatoire, 0 si aucune : affichée sur l'annonce et avant le paiement" erreur={erreurs.franchise}>
                  <Saisie type="number" min={0} inputMode="numeric" value={form.franchise} onChange={(e) => champ("franchise")(e.target.value)} />
                </Champ>
              </div>
              <Interrupteur label="Engagement du propriétaire : « Mon assurance couvre un autre conducteur »" checked={!!form.assurance_autre_conducteur} onChange={champ("assurance_autre_conducteur")} />
            </div>
          )}
          <Interrupteur label="Proposé avec chauffeur" checked={form.avec_chauffeur} onChange={champ("avec_chauffeur")} />
          <Interrupteur label="Engagement du propriétaire : « Mon assurance couvre la conduite par un chauffeur partenaire et le transport de mes passagers » (avec chauffeur ou en transfert)"
            checked={!!form.assurance_chauffeur_passagers} onChange={champ("assurance_chauffeur_passagers")} />
          <p className="text-xs text-muted">Un simple engagement, sans justificatif : le contrat B4 rappelle la responsabilité du propriétaire.</p>
        </Niveau>

        <details className="rounded-2xl border border-gray-100 p-3">
          <summary className="text-sm font-bold text-dark cursor-pointer">Plus d&apos;informations (facultatif)</summary>
          <div className="space-y-3 pt-3">
            <div className="grid grid-cols-2 gap-3">
              <Champ label="Année"><Saisie type="number" min={1980} max={2100} value={form.annee} onChange={(e) => champ("annee")(e.target.value)} /></Champ>
              <Champ label="Valises" erreur={erreurs.bagages}><Saisie type="number" min={0} value={form.bagages} onChange={(e) => champ("bagages")(e.target.value)} /></Champ>
              <Champ label="Boîte"><Liste value={form.boite} onChange={(e) => champ("boite")(e.target.value as Formulaire["boite"])} options={opts(BOITES)} /></Champ>
              <Champ label="Carburant"><Liste value={form.carburant} onChange={(e) => champ("carburant")(e.target.value as Formulaire["carburant"])} options={opts(CARBURANTS)} /></Champ>
              <Champ label="Numéro de châssis (VIN)" erreur={erreurs.numero_chassis}><Saisie value={form.numero_chassis ?? ""} onChange={(e) => champ("numero_chassis")(e.target.value)} /></Champ>
              <Champ label="1re mise en circulation" erreur={erreurs.premiere_circulation}><Saisie type="date" value={form.premiere_circulation} onChange={(e) => champ("premiere_circulation")(e.target.value)} /></Champ>
              <Champ label="Couleur"><Saisie value={form.couleur ?? ""} onChange={(e) => champ("couleur")(e.target.value)} /></Champ>
              <Champ label="Kilométrage" erreur={erreurs.kilometrage}><Saisie type="number" min={0} value={form.kilometrage} onChange={(e) => champ("kilometrage")(e.target.value)} /></Champ>
              <Champ label="Km inclus par jour" aide="Vide : illimité" erreur={erreurs.km_inclus_jour}><Saisie type="number" min={0} value={form.km_inclus_jour} onChange={(e) => champ("km_inclus_jour")(e.target.value)} /></Champ>
              <Champ label="Zone de prise en charge"><Saisie value={form.zone_prise_en_charge ?? ""} onChange={(e) => champ("zone_prise_en_charge")(e.target.value)} placeholder="Lomé et environs" /></Champ>
              <Champ label="Ordre d'affichage"><Saisie type="number" min={0} value={form.ordre} onChange={(e) => champ("ordre")(e.target.value)} /></Champ>
            </div>
            <fieldset>
              <legend className="block text-xs font-bold text-dark uppercase tracking-wide mb-1.5">Équipements de sécurité</legend>
              <div className="flex flex-wrap gap-2">
                {EQUIPEMENTS.map(([code, libelle]) => {
                  const actif = (form.equipements_securite ?? []).includes(code);
                  return (
                    <button key={code} type="button" aria-pressed={actif}
                      onClick={() => champ("equipements_securite")(actif ? (form.equipements_securite ?? []).filter((x) => x !== code) : [...(form.equipements_securite ?? []), code])}
                      className={actif ? "px-3 py-1.5 rounded-full text-sm border bg-primary text-white border-primary" : "px-3 py-1.5 rounded-full text-sm border bg-surface text-dark border-gray-200"}>
                      {libelle}
                    </button>
                  );
                })}
              </div>
            </fieldset>
            <Interrupteur label="Peut sortir du territoire (assurance des pays traversés)" checked={!!form.sortie_territoire} onChange={champ("sortie_territoire")} />
            <Interrupteur label="Fumeur accepté" checked={!!form.fumeur} onChange={champ("fumeur")} />
            <Interrupteur label="Animaux acceptés" checked={!!form.animaux} onChange={champ("animaux")} />
            <Champ label="Description"><Zone value={form.description} onChange={(e) => champ("description")(e.target.value)} /></Champ>
          </div>
        </details>
        <Interrupteur label="Proposé aux voyageurs" checked={form.actif} onChange={champ("actif")} />
        {edition && edition !== "nouvelle" && (
          <>
            <DossierPartenaire objet="vehicule" id={edition.id} />
            <PrixVehiculeTransfert vehiculeId={edition.id} />
            <Indisponibilites categorieId={edition.id} />
          </>
        )}
        {erreurs.actif && <p role="alert" className="text-xs text-red-600">{erreurs.actif}</p>}
      </Panneau>
    </div>
  );
}
