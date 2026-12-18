import { formats } from "@/lib/utils";

/** The back-office stays in French (ADR-046). */
const french = formats("fr");

export const day = (value: string | null) => (value ? french.formatDate(value, { day: "numeric", month: "long", year: "numeric" }) : "-");
export const moment = (value: string | null) => (value ? french.formatDateTime(value) : "-");
