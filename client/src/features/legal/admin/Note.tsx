import { AlertTriangle, Info } from "lucide-react";
import { cn } from "@/lib/utils";

/** An explanation of the screen: blue to inform, amber to warn before an action that cannot be undone. */
export default function Note({ tone = "info", title, children }: { tone?: "info" | "warning"; title?: string; children: React.ReactNode }) {
  const Icon = tone === "warning" ? AlertTriangle : Info;
  return (
    <div role="note" className={cn("flex gap-3 rounded-2xl border px-4 py-3 text-sm",
      tone === "warning" ? "bg-amber-50 border-amber-200 text-amber-900" : "bg-sky-50 border-sky-200 text-sky-900")}>
      <Icon size={18} className="shrink-0 mt-0.5" aria-hidden />
      <div className="space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {children}
      </div>
    </div>
  );
}
