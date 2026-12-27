"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useDebounced } from "@/lib/useAdminList";
import type { PassView } from "./types";
import { field, Problem, problemText } from "./ui";
import type { Post } from "./usePost";

export default function NameSearch({ post, momentId, invited, onChoose, onHonour }: { post: Post; momentId: string; invited: boolean; onChoose: (found: PassView) => void; onHonour: () => void }) {
  const [text, setText] = useState("");
  const query = useDebounced(text.trim());
  const { data, isFetching, error } = useQuery({
    queryKey: ["entree", post.token, "recherche", momentId, query, post.alone, post.waiting], queryFn: () => post.search(momentId, query), networkMode: "always", retry: false, enabled: query.length >= 2, gcTime: 0,
  });
  return (
    <div className="space-y-3">
      <label className="block space-y-1.5">
        <span className="font-semibold text-dark">{invited ? "Nom de la famille" : "Nom ou numéro du billet"}</span>
        <input type="search" autoFocus autoComplete="off" value={text} onChange={(e) => setText(e.target.value)} className={field} />
      </label>
      <p className="text-sm text-muted">Avant de faire entrer, demandez {invited ? "la fin du numéro de téléphone, ou qui a invité la personne" : <>la fin du numéro du billet, ou qui l&apos;a acheté</>}.</p>
      {error && <Problem>{problemText(error)}</Problem>}
      {data && !isFetching && data.length === 0 && <p role="status" className="rounded-2xl bg-surface border border-gray-200 p-4">{invited && post.alone ? "Aucun invité à ce nom sur ce téléphone. Appelez le protocole ou le responsable." : invited ? "Aucun invité à ce nom. Écrivez-le en entier." : "Aucun billet à ce nom."}</p>}
      <ul className="space-y-2">
        {data?.map((found) => ("honour" in found && found.honour) ? (
          <li key={found.id}><button type="button" onClick={onHonour} className="w-full text-left rounded-2xl bg-amber-100 text-amber-950 border border-amber-300 p-4 font-bold text-lg">Appeler le protocole</button></li>
        ) : "holder" in found && (
          <li key={found.id}>
            <button type="button" onClick={() => onChoose(found)} className="w-full text-left rounded-2xl bg-surface border border-gray-200 p-4 hover:border-primary">
              <span className="block font-bold text-lg text-dark">{found.holder}</span>
              <span className="block text-muted">{[found.label, found.number, found.table && `Table ${found.table}`].filter(Boolean).join(" · ")}</span>
              {found.phone_end && <span className="block text-muted">Téléphone finissant par {found.phone_end}</span>}
              <span className={found.left ? "font-semibold text-green-700" : "font-semibold text-red-700"}>{found.left ? `${found.left} sur ${found.places} à entrer` : "Déjà entré"}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
