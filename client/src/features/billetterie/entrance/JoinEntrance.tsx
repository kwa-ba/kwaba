"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { estErreurApi } from "@/lib/api";
import { joinEntrance } from "./api";
import { field, primary, Problem, problemText, Screen } from "./ui";

export default function JoinEntrance({ link }: { link: string }) {
  const router = useRouter();
  const [person, setPerson] = useState("");
  const join = useMutation({ mutationFn: () => joinEntrance(link, person.trim()), onSuccess: ({ token }) => router.replace(`/entree/poste/${token}`) });
  const unknown = estErreurApi(join.error) && join.error.response?.status === 404;
  return (
    <Screen title="Aider à l'entrée" subtitle="Ce téléphone servira à scanner les billets.">
      <form method="post" onSubmit={(e) => { e.preventDefault(); join.mutate(); }} className="space-y-4">
        <label className="block space-y-1.5">
          <span className="font-semibold text-dark">Votre prénom et votre nom</span>
          <input required minLength={2} maxLength={60} autoComplete="name" value={person} onChange={(e) => setPerson(e.target.value)} className={field} />
        </label>
        <button type="submit" disabled={join.isPending} className={primary}>Demander l&apos;accès</button>
      </form>
      {join.isError && <Problem>{unknown ? "Ce lien n'existe pas. Demandez-le à l'équipe." : problemText(join.error)}</Problem>}
    </Screen>
  );
}
