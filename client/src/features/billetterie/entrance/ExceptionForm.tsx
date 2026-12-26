"use client";

import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { letInByException } from "./api";
import { field, primary, Problem, problemText } from "./ui";

/** Someone who is not on the list: decided by the manager, on the places kept in reserve. */
export default function ExceptionForm({ token, momentId, onDone }: { token: string; momentId: string; onDone: (name: string) => void }) {
  const [form, setForm] = useState({ name: "", count: "1", reason: "", manager_code: "" });
  // One identifier for this form: sending it again after a network failure never lets two people in
  const attempt = useRef<string>(undefined);
  const send = useMutation({
    mutationFn: () => letInByException(token, { moment_id: momentId, ...form, count: Number(form.count), attempt: (attempt.current ??= crypto.randomUUID()) }),
    onSuccess: () => onDone(form.name),
  });
  const input = (key: keyof typeof form, label: string, props: React.InputHTMLAttributes<HTMLInputElement>) => (
    <label className="block space-y-1.5">
      <span className="font-semibold text-dark">{label}</span>
      <input required autoComplete="off" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} className={field} {...props} />
    </label>
  );
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); send.mutate(); }} className="space-y-3">
      {input("name", "Nom", { minLength: 2, maxLength: 80 })}
      {input("count", "Nombre de personnes", { type: "number", min: 1, inputMode: "numeric" })}
      {input("reason", "Raison", { minLength: 3, maxLength: 200, placeholder: "Oublié dans la liste" })}
      {input("manager_code", "Code du responsable", { type: "password", autoComplete: "one-time-code", inputMode: "numeric", pattern: "[0-9]{6}", maxLength: 6 })}
      <button type="submit" disabled={send.isPending} className={primary}>Valider l&apos;exception</button>
      {send.isError && <Problem>{problemText(send.error)}</Problem>}
    </form>
  );
}
