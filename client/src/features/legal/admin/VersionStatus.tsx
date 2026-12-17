import { CalendarClock, FilePen, ShieldCheck } from "lucide-react";
import type { LegalDocumentScreen, NoticeProgress } from "../types";
import { day, moment } from "./dates";

/** Where the document stands: the version customers accept today, the one announced, the draft in progress. */
export default function VersionStatus({ screen }: { screen: LegalDocumentScreen }) {
  const { in_force: inForce, upcoming, draft } = screen;
  return (
    <div className="grid gap-3 md:grid-cols-3">
      <Card icon={<ShieldCheck size={18} aria-hidden />} title="En vigueur"
        help="Le texte que les clients acceptent aujourd'hui en réservant, affiché sur le site.">
        {inForce ? (
          <>
            <p className="font-heading font-bold text-dark text-lg">Version {inForce.number}</p>
            <p>Depuis le {day(inForce.effective_on)}</p>
            <p className="text-xs text-gray-500">Publiée par {inForce.published_by || "-"} le {moment(inForce.published_at)}</p>
          </>
        ) : (
          <p>Aucune version publiée : la page du site indique que le document est momentanément indisponible.</p>
        )}
      </Card>

      <Card icon={<CalendarClock size={18} aria-hidden />} title="Annoncée"
        help="Publiée, mais pas encore en vigueur : le site l'annonce au-dessus du texte actuel.">
        {upcoming ? (
          <>
            <p className="font-heading font-bold text-dark text-lg">Version {upcoming.number}</p>
            <p>S&apos;appliquera le {day(upcoming.effective_on)}</p>
            {upcoming.notices && <NoticeBar progress={upcoming.notices} />}
          </>
        ) : (
          <p>Aucune version en attente.</p>
        )}
      </Card>

      <Card icon={<FilePen size={18} aria-hidden />} title="Brouillon"
        help="Visible seulement ici. Il ne change rien sur le site tant qu'il n'est pas publié.">
        {draft ? (
          <>
            <p className="font-heading font-bold text-dark text-lg">En cours</p>
            <p className="text-xs text-gray-500">Enregistré par {draft.updated_by || "-"} le {moment(draft.updated_at)}</p>
          </>
        ) : (
          <p>Aucun brouillon.</p>
        )}
      </Card>
    </div>
  );
}

function Card({ icon, title, help, children }: { icon: React.ReactNode; title: string; help: string; children: React.ReactNode }) {
  return (
    <section className="bg-surface rounded-2xl border border-gray-100 p-4 text-sm text-gray-700 space-y-1">
      <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-brand">{icon}{title}</p>
      <p className="text-xs text-gray-500">{help}</p>
      <div className="pt-2 space-y-0.5">{children}</div>
    </section>
  );
}

/** Emails announcing the change: sent in batches of 200 every 5 minutes by the agenda worker. */
export function NoticeBar({ progress }: { progress: NoticeProgress }) {
  const done = progress.sent + progress.failed;
  const percent = progress.total ? Math.round((done / progress.total) * 100) : 100;
  return (
    <div className="pt-1">
      <div className="h-2 rounded-full bg-gray-100 overflow-hidden" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}
        aria-label="Envoi des emails">
        <div className="h-full bg-primary" style={{ width: `${percent}%` }} />
      </div>
      <p className="text-xs text-gray-500 mt-1">
        Emails : {progress.sent} envoyé(s) sur {progress.total}
        {progress.failed > 0 && ` · ${progress.failed} non envoyé(s) (compte fermé ou adresse refusée)`}
        {done < progress.total && " · envoi en cours, 200 toutes les 5 minutes"}
      </p>
    </div>
  );
}
