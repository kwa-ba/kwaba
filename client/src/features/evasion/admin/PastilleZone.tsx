import { cn } from "@/lib/utils";

/** « ● Ouverte » / « ● Fermée ». */
export default function PastilleZone({ ouverte }: { ouverte: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-semibold",
      ouverte ? "bg-primary/10 text-brand" : "bg-light-muted text-muted")}>
      <span aria-hidden className={cn("w-1.5 h-1.5 rounded-full", ouverte ? "bg-primary" : "bg-gray-400")} />
      {ouverte ? "Ouverte" : "Fermée"}
    </span>
  );
}
