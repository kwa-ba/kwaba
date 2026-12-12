"use client";

export { toutCoche } from "./controles";

/** The checklist of a mission: every line ticked before the agent can validate (the server checks it too). */
export default function ListeControles({ titre, libelles, valeurs, onChange, disabled }: {
  titre: string;
  libelles: Record<string, string>;
  valeurs: Record<string, boolean>;
  onChange: (valeurs: Record<string, boolean>) => void;
  disabled?: boolean;
}) {
  const cles = Object.keys(libelles);
  const faits = cles.filter((cle) => valeurs[cle]).length;
  return (
    <section className="bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xs font-bold uppercase tracking-wide text-gray-500">{titre}</h2>
        <span className={faits === cles.length ? "text-xs font-bold text-green-700" : "text-xs font-bold text-gray-500"}>{faits}/{cles.length}</span>
      </div>
      {cles.map((cle) => (
        <label key={cle} className="flex items-start gap-3 bg-gray-50 rounded-xl px-3 py-3.5 text-sm text-dark">
          <input type="checkbox" checked={!!valeurs[cle]} disabled={disabled}
            onChange={(e) => onChange({ ...valeurs, [cle]: e.target.checked })} className="mt-0.5 w-5 h-5 accent-primary shrink-0" />
          {libelles[cle]}
        </label>
      ))}
    </section>
  );
}
