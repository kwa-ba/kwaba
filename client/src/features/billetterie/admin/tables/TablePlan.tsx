"use client";

import { useRef, useState } from "react";
import { cn } from "@/lib/utils";
import type { Plan } from "../guests/types";
import { inside, PLAN_WIDTH, planHeight } from "./seating";

type Item = { kind: "table" | "zone"; index: number };
type Drag = Item & { startX: number; startY: number; x: number; y: number; moved: boolean };
const SIZE = 92;
/** Under this distance, a finger that trembles only chooses. */
const TREMBLE = 6;
const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-2, 0], ArrowRight: [2, 0], ArrowUp: [0, -2], ArrowDown: [0, 2] };

/** Room seen from above. Tables and marks move with the finger, the mouse or the arrow keys. */
export default function TablePlan({ plan, count, chosen, onChoose, onMove, onDropHousehold, readOnly }: {
  plan: Plan; count: (table: string) => number; chosen: string | null; onChoose: (id: string) => void;
  onMove: (plan: Plan) => void; onDropHousehold: (household: string, table: string) => void; readOnly: boolean;
}) {
  const room = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const moved = (item: Item, x: number, y: number): Plan => {
    const put = <T extends { x: number; y: number }>(list: T[], kind: Item["kind"]) => (kind === item.kind ? list.map((e, i) => (i === item.index ? { ...e, x: inside(x), y: inside(y) } : e)) : list);
    return { tables: put(plan.tables, "table"), zones: put(plan.zones, "zone") };
  };
  const shown = drag?.moved ? moved(drag, drag.x, drag.y) : plan;

  const handlers = (item: Item) => (readOnly ? {} : {
    onPointerDown: (e: React.PointerEvent<HTMLElement>) => {
      if (e.button !== 0) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      const { x, y } = plan[item.kind === "table" ? "tables" : "zones"][item.index];
      setDrag({ ...item, startX: e.clientX, startY: e.clientY, x, y, moved: false });
    },
    onPointerMove: (e: React.PointerEvent<HTMLElement>) => {
      if (!drag || !room.current) return;
      const [dx, dy] = [e.clientX - drag.startX, e.clientY - drag.startY];
      if (!drag.moved && Math.hypot(dx, dy) < TREMBLE) return;
      const { width, height } = room.current.getBoundingClientRect();
      const from = plan[item.kind === "table" ? "tables" : "zones"][item.index];
      setDrag({ ...drag, x: from.x + (dx / width) * 100, y: from.y + (dy / height) * 100, moved: true });
    },
    onPointerUp: () => { if (drag?.moved) onMove(moved(drag, drag.x, drag.y)); setDrag(null); },
    onPointerCancel: () => setDrag(null),
    onKeyDown: (e: React.KeyboardEvent) => {
      const step = ARROWS[e.key];
      if (!step) return;
      e.preventDefault();
      const from = plan[item.kind === "table" ? "tables" : "zones"][item.index];
      onMove(moved(item, from.x + step[0], from.y + step[1]));
    },
  });

  return (
    <div className="overflow-x-auto rounded-2xl border border-gray-200 bg-surface">
      <div ref={room} role="group" aria-label="Plan de la salle" className="relative" style={{ minWidth: PLAN_WIDTH, height: planHeight(plan.tables.length) }}>
        {shown.zones.map((z, index) => (
          <button key={index} type="button" {...handlers({ kind: "zone", index })} disabled={readOnly} aria-label={`Repère ${z.name}, flèches du clavier pour déplacer`} style={{ left: `${z.x}%`, top: `${z.y}%` }}
            className={cn("absolute -translate-x-1/2 -translate-y-1/2 rounded-lg border border-dashed border-gray-400 bg-gray-50 px-3 py-1.5 text-sm font-semibold text-dark whitespace-nowrap select-none", !readOnly && "cursor-move touch-none")}>{z.name}</button>
        ))}
        {shown.tables.map((t, index) => {
          const people = t.id ? count(t.id) : 0;
          const over = people > t.seats;
          return (
            <button key={t.id ?? `n${t.number}`} type="button" {...handlers({ kind: "table", index })} aria-pressed={chosen === t.id}
              aria-label={`Table ${t.number}, ${people} sur ${t.seats} places${over ? ", trop pleine" : ""}`}
              onClick={() => t.id && onChoose(t.id)}
              onDragOver={(e) => { if (!readOnly) e.preventDefault(); }}
              onDrop={(e) => { e.preventDefault(); const id = e.dataTransfer.getData("text/plain"); if (id && t.id) onDropHousehold(id, t.id); }}
              style={{ left: `${t.x}%`, top: `${t.y}%`, width: SIZE, height: SIZE }}
              className={cn("absolute -translate-x-1/2 -translate-y-1/2 rounded-full select-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-primary", !readOnly && "touch-none", drag?.moved && drag.kind === "table" && drag.index === index && "z-10 cursor-grabbing")}>
              <svg viewBox="0 0 100 100" aria-hidden className="absolute inset-0 pointer-events-none">
                {Array.from({ length: t.seats }, (_, i) => {
                  const angle = (i / t.seats) * 2 * Math.PI - Math.PI / 2;
                  return <circle key={i} cx={50 + 43 * Math.cos(angle)} cy={50 + 43 * Math.sin(angle)} r={t.seats > 16 ? 3 : 5} className={i < people ? (over ? "fill-red-600" : "fill-primary") : "fill-gray-300"} />;
                })}
                <circle cx={50} cy={50} r={33} strokeWidth={chosen === t.id ? 4 : 1.5} className={cn(over ? "fill-red-50 stroke-red-600" : "fill-canvas", !over && (chosen === t.id ? "stroke-primary" : "stroke-gray-300"))} />
              </svg>
              <span className="relative block font-heading font-bold text-xl leading-none text-dark">{t.number}</span>
              <span className={cn("relative block text-xs tabular-nums mt-0.5", over ? "font-bold text-red-700" : "text-dark")}>{people}/{t.seats}{over && " !"}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
