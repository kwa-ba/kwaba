"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import type { AdminEvent } from "./types";

/** Pages of an event in the back-office. */
export default function EventTabs({ event }: { event: AdminEvent }) {
  const pathname = usePathname();
  const base = `/backoffice/billetterie/${event.id}`;
  const tabs = [{ href: base, label: "Événement" }, ...(event.kind === "private" ? [{ href: `${base}/invites`, label: "Invités" }, { href: `${base}/tables`, label: "Tables" }] : event.status !== "draft" ? [{ href: `${base}/acheteurs`, label: "Acheteurs" }, { href: `${base}/retours`, label: "Retours" }] : []), { href: `${base}/couleurs`, label: event.kind === "private" ? "Carte et couleurs" : "Couleurs" }, ...(event.kind === "private" ? [{ href: `${base}/impressions`, label: "Impressions" }] : [])];
  return (
    <nav aria-label="Pages de l'événement" className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-gray-200">
      {tabs.map(({ href, label }) => (
        <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}
          className={cn("px-4 py-3 text-sm font-semibold whitespace-nowrap border-b-2 -mb-px", pathname === href ? "border-primary text-brand" : "border-transparent text-muted hover:text-dark")}>{label}</Link>
      ))}
    </nav>
  );
}
