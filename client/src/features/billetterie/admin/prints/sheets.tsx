import { codeAddress } from "../../entrance/code";
import { eventDates } from "../../display";
import CodePicture from "../../style/CodePicture";
import { PALETTES, styleFrom } from "../../style/colours";
import { cardFont } from "../../style/font";
import type { PrintedCode } from "../guests/api";
import type { GuestList, Household } from "../guests/types";
import { heldBy, isSure } from "../tables/seating";
import type { AdminEvent, AdminMoment } from "../types";

export interface SheetData { event: AdminEvent; moment: AdminMoment; list: GuestList; codes: PrintedCode[]; showTable: boolean }

const cell = "border-b border-gray-400 py-2 pr-4 text-left align-top";
const byName = (a: Household, b: Household) => a.name.localeCompare(b.name, "fr");

function Heading({ title, event, moment }: { title: string } & Pick<SheetData, "event" | "moment">) {
  const dates = eventDates(moment.starts_at, "fr");
  return <header className="mb-5"><h2 className="font-heading font-bold text-2xl">{title}</h2><p>{event.title}, {moment.name}. {dates.long}, {dates.time}.</p></header>;
}

const Tick = () => <span className="inline-block w-5 h-5 border-2 border-black rounded-sm" />;

/** The guests of honour are not on it: the reception does not see their names (R26). */
export function EntryList({ event, moment, list, showTable }: SheetData) {
  const table = new Map(list.tables.map((t) => [t.id, t.number]));
  const shown = list.households.filter((h) => !h.honour && heldBy(h, moment.id) > 0).sort(byName);
  // Without an answer there is no QR code, and no entry without the manager (R7)
  const sure = shown.filter(isSure);
  const silent = shown.filter((h) => !isSure(h));
  const rows = (households: Household[]) => households.map((h) => (
    <tr key={h.id} className="break-inside-avoid">
      <td className={cell}><Tick /></td><th scope="row" className={`${cell} font-bold`}>{h.name}</th><td className={`${cell} tabular-nums`}>{heldBy(h, moment.id)}</td>
      {showTable && <td className={`${cell} tabular-nums`}>{h.table ? table.get(h.table) : ""}</td>}
      <td className={cell}>{[h.no_smartphone && "À accompagner", h.note].filter(Boolean).join(". ")}</td>
    </tr>
  ));
  const head = <thead><tr>{["Entrés", "Nom", "Personnes", ...(showTable ? ["Table"] : []), "Note"].map((t) => <th key={t} scope="col" className={cell}>{t}</th>)}</tr></thead>;
  return (
    <div className="text-sm">
      <Heading title="Liste de l'entrée" event={event} moment={moment} />
      <table className="w-full">{head}<tbody>{rows(sure)}</tbody></table>
      {silent.length > 0 && <><h3 className="font-heading font-bold text-lg mt-8 mb-2 break-after-avoid">Sans réponse : demander au responsable</h3><table className="w-full">{head}<tbody>{rows(silent)}</tbody></table></>}
      <p className="mt-6">Un nom absent de cette liste ? Appelez le responsable, sans dire que la personne n&apos;est pas invitée : elle est peut-être reçue par le protocole.</p>
    </div>
  );
}

export function TableSheet({ event, moment, list }: SheetData) {
  const coming = list.households.filter((h) => heldBy(h, moment.id) > 0).sort(byName);
  const nowhere = coming.filter((h) => !h.table);
  const line = (h: Household) => <li key={h.id} className="flex justify-between gap-3"><span>{h.honour ? "Invité d'honneur" : h.name}{!isSure(h) && " (sans réponse)"}</span><span className="tabular-nums">{heldBy(h, moment.id)}</span></li>;
  return (
    <div className="text-sm">
      <Heading title="Plan de table" event={event} moment={moment} />
      <div className="columns-2 sm:columns-3 print:columns-3 gap-6">
        {[...list.tables].sort((a, b) => a.number - b.number).map((t) => {
          const seated = coming.filter((h) => h.table === t.id);
          return (
            <section key={t.id} className="break-inside-avoid border border-gray-500 rounded-lg p-3 mb-4">
              <h3 className="font-heading font-bold text-lg flex justify-between gap-2"><span>Table {t.number}</span><span className="font-normal text-sm tabular-nums">{seated.reduce((sum, h) => sum + heldBy(h, moment.id), 0)} sur {t.seats}</span></h3>
              <ul className="mt-1 space-y-1">{seated.length ? seated.map(line) : <li>Personne</li>}</ul>
            </section>
          );
        })}
      </div>
      {nowhere.length > 0 && <section className="mt-4"><h3 className="font-heading font-bold text-lg">Sans table</h3><ul className="space-y-1 max-w-sm">{nowhere.map(line)}</ul></section>}
    </div>
  );
}

export function HonourSheet({ event, moment, list }: SheetData) {
  const table = new Map(list.tables.map((t) => [t.id, t.number]));
  return (
    <div className="text-sm">
      <Heading title="Invités d'honneur, pour le protocole" event={event} moment={moment} />
      <table className="w-full">
        <thead><tr>{["Arrivés", "Nom", "Titre", "Avec la délégation", "Table", "Note"].map((t) => <th key={t} scope="col" className={cell}>{t}</th>)}</tr></thead>
        <tbody>{list.households.filter((h) => h.honour && heldBy(h, moment.id) > 0).sort(byName).map((h) => (
          <tr key={h.id} className="break-inside-avoid"><td className={cell}><Tick /></td><th scope="row" className={`${cell} font-bold`}>{h.name}</th><td className={cell}>{h.title}</td><td className={`${cell} tabular-nums`}>{heldBy(h, moment.id)}</td><td className={cell}>{h.table ? table.get(h.table) : ""}</td><td className={cell}>{h.note}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

/** Four on a page. The table is not written: it is told at the entrance. */
export function Cards({ event, moment, codes, households }: SheetData & { households: Household[] }) {
  const style = event.style ?? styleFrom(PALETTES[0].colours);
  const dates = eventDates(moment.starts_at, "fr");
  return (
    <div className={`${cardFont.variable} grid grid-cols-1 sm:grid-cols-2 print:grid-cols-2 gap-4`}>
      {[...households].sort(byName).map((h) => {
        const code = codes.find((c) => c.household === h.id && c.moment === moment.id)!;
        return (
          <section key={h.id} className="break-inside-avoid border border-gray-400 rounded-xl p-5 text-center print:h-[125mm] flex flex-col items-center justify-between gap-3">
            <div>
              <p className="font-(family-name:--font-card) text-2xl leading-tight">{event.card?.hosts || event.title}</p>
              <p className="mt-1 text-sm">{dates.long}, {dates.time}<br />{moment.place}</p>
            </div>
            <CodePicture text={codeAddress(window.location.origin, code.code)} style={style} title={`QR code de ${h.name}`} className="w-[46mm] h-auto" />
            <div>
              <p className="font-(family-name:--font-card) text-2xl leading-tight">{h.name}</p>
              <p className="text-sm">{code.places} {code.places > 1 ? "places, enfants compris" : "place"}</p>
              <p className="text-sm mt-1">Carte perdue ? Dites votre nom à l&apos;entrée.</p>
            </div>
          </section>
        );
      })}
    </div>
  );
}
