"use client";

import { useState } from "react";
import { dropStored } from "./store";
import { primary, secondary } from "./ui";
import type { Post } from "./usePost";
import { forgetPage } from "./worker";

/** Main phone given back or lent after the event: the guest list leaves it at once. Never with entries still to send. */
export default function ForgetPhone({ post }: { post: Post }) {
  const [asked, setAsked] = useState(false);
  const [pending, setPending] = useState(false);
  if (!post.keeps) return null;

  const forget = async () => {
    setPending(true);
    dropStored(post.token);
    await forgetPage().catch(() => undefined);
    // Leaves the page: open, it would load the list again
    window.location.replace("/");
  };

  if (post.waiting > 0) return <p className="mt-3 text-muted">Pour effacer la liste de ce téléphone, attendez que toutes les entrées soient envoyées.</p>;
  if (!asked) return <button type="button" onClick={() => setAsked(true)} className="mt-2 min-h-[44px] font-semibold underline underline-offset-4">Effacer ce téléphone</button>;
  return (
    <div role="alert" className="mt-3 space-y-3">
      <p className="font-semibold">Effacer la liste des invités de ce téléphone ? Il ne pourra plus continuer sans réseau, sauf si vous rouvrez cette page.</p>
      <button type="button" disabled={pending} onClick={forget} className={primary}>Effacer la liste</button>
      <button type="button" disabled={pending} onClick={() => setAsked(false)} className={secondary}>Annuler</button>
    </div>
  );
}
