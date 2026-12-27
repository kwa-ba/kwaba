"use client";

import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Download, FileSpreadsheet } from "lucide-react";
import { toast } from "sonner";
import Panneau, { Champ, Liste } from "@/components/backoffice/Panneau";
import { errorLines } from "../form";
import { groupOptions } from "./Groups";
import { checkFile, importFile, readTemplate } from "./api";
import type { GuestGroup, GuestList } from "./types";

/** Reads the file, shows what will be added, then adds it. */
export default function ImportPanel({ eventId, groups, onClose, onSaved }: { eventId: string; groups: GuestGroup[]; onClose: () => void; onSaved: (list: GuestList) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [group, setGroup] = useState("");
  const check = useMutation({ mutationFn: ({ chosen, to }: { chosen: File; to: string }) => checkFile(eventId, chosen, to) });
  const save = useMutation({ mutationFn: () => importFile(eventId, file!, group), onSuccess: onSaved });
  const rows = check.data?.rows ?? [];
  const refusal = check.data?.refusal ?? [];
  const correct = rows.filter((r) => !r.errors.length && !r.duplicate);
  const refused = rows.filter((r) => r.errors.length || r.duplicate);
  const places = correct.reduce((n, r) => n + r.places, 0);

  const template = async () => {
    try {
      const url = URL.createObjectURL(await readTemplate(eventId));
      const link = Object.assign(document.createElement("a"), { href: url, download: "invites.xlsx" });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      toast.error("Téléchargement impossible. Vérifiez votre connexion.");
    }
  };
  const error = save.error ?? check.error;
  return (
    <Panneau ouvert titre="Importer une liste" onFermer={onClose} envoi={check.isPending || save.isPending} onValider={correct.length && !refusal.length ? () => save.mutate() : undefined} libelle={`Ajouter ${correct.length} foyer${correct.length > 1 ? "s" : ""}`}>
      <p className="text-sm text-dark">Une ligne par foyer, avec une première ligne de titres. Seul « Nom » est obligatoire.</p>
      <button type="button" onClick={template} className="inline-flex items-center gap-2 text-sm font-bold text-brand hover:underline"><Download size={16} aria-hidden /> Télécharger le modèle Excel</button>
      {groups.length > 0 && (
        <Champ label="Liste de quel groupe ?" aide="Pour les lignes sans groupe. Une colonne « Groupe » dans le fichier passe avant.">
          <Liste value={group} onChange={(e) => {
            setGroup(e.target.value);
            save.reset();
            if (file) check.mutate({ chosen: file, to: e.target.value });
          }} options={groupOptions(groups, "Écrit dans le fichier")} />
        </Champ>
      )}
      <input ref={input} type="file" accept=".xlsx,.csv" aria-label="Liste des invités" className="sr-only" tabIndex={-1} onChange={(e) => {
        const chosen = e.target.files?.[0];
        // Emptied: the same file, corrected, can be chosen again
        e.target.value = "";
        if (!chosen) return;
        setFile(chosen);
        save.reset();
        check.mutate({ chosen, to: group });
      }} />
      <button type="button" onClick={() => input.current?.click()} disabled={check.isPending} className="w-full rounded-2xl border-2 border-dashed border-gray-300 p-5 text-sm font-semibold text-dark hover:bg-gray-50 grid place-items-center gap-2">
        <FileSpreadsheet size={26} className="text-brand" aria-hidden />{check.isPending ? "Lecture…" : file ? file.name : "Choisir un fichier Excel ou CSV"}
      </button>
      {error && <p role="alert" className="text-sm text-red-600">{errorLines(error).join(" ")}</p>}
      {rows.length > 0 && !check.isPending && (
        <div role="status" className="text-sm text-dark"><strong>{correct.length} foyer{correct.length > 1 ? "s" : ""} à ajouter</strong>, soit {places} place{places > 1 ? "s" : ""}.</div>
      )}
      {refusal.length > 0 && !check.isPending && (
        <div role="alert" className="rounded-xl bg-red-50 text-red-800 p-3 text-sm space-y-1">
          <p className="font-bold">Il n&apos;y a pas assez de places : rien ne sera ajouté.</p>
          {refusal.map((line) => <p key={line}>{line}</p>)}
        </div>
      )}
      {refused.length > 0 && !check.isPending && (
        <div className="rounded-xl bg-amber-50 text-amber-900 p-3 text-sm space-y-1.5">
          <p className="font-bold">{refused.length} ligne{refused.length > 1 ? "s" : ""} laissée{refused.length > 1 ? "s" : ""} de côté</p>
          <ul className="space-y-1 max-h-60 overflow-y-auto">{refused.map((r) => <li key={r.line}>Ligne {r.line}, {r.name || "sans nom"} : {r.errors.length ? r.errors.join(" ") : "déjà dans la liste."}</li>)}</ul>
        </div>
      )}
    </Panneau>
  );
}
