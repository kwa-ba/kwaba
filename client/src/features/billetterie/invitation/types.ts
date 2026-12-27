import type { EventStyle } from "../style/types";
import type { Former } from "../types";

export interface CardText { intro: string; hosts: string; text: string; contact_name: string; contact_phone: string }
export interface Voice { language: string; name: string; url: string }

export interface CardMoment {
  id: string;
  name: string;
  starts_at: string;
  ends_at: string;
  place: string;
  /** null: entrance not checked, or the household does not come. */
  code: string | null;
  number: string | null;
  entered: number;
}

export interface OpenCard {
  state: "open";
  style: EventStyle | null;
  event: { title: string; card: CardText | null };
  voices: Voice[];
  answers_until: string;
  can_answer: boolean;
  /** What changed since this household was invited. */
  news: (Former & { id: string })[];
  /** Phones that show the QR code. */
  phones: number;
  household: { name: string; places: number; helper: string; coming: string[] | null; people: number; children: number; call_asked: boolean };
  moments: CardMoment[];
}
export interface LockedCard { state: "other_phone"; style: EventStyle | null; request: "waiting" | "refused" | null }
export interface CancelledCard { state: "cancelled"; style: EventStyle | null; event: OpenCard["event"] }
export type Card = OpenCard | LockedCard | CancelledCard;

export interface GuestAnswer { coming: string[]; people: number; children: number }
export type CardRefusal = "other_phone" | "too_many" | "closed" | "full" | "wrong";
