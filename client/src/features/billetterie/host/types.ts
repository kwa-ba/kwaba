import type { GuestGroup, MomentCount, PhoneRequest } from "../admin/guests/types";
import type { CardText, Voice } from "../invitation/types";
import type { EventStyle } from "../style/types";

export interface HostMoment extends MomentCount {
  starts_at: string;
  ends_at: string;
  place: string;
  /** null: entrance not checked. */
  entered: number | null;
}

/** Without a phone number, a link or a QR code. */
export interface HostHousehold {
  id: string;
  name: string;
  places: number;
  moments: string[];
  coming: string[] | null;
  people: number;
  children: number;
  honour: boolean;
  group: string | null;
  arrived: number;
}

export interface HostView {
  status: "draft" | "published" | "cancelled";
  title: string;
  style: EventStyle | null;
  card: CardText | null;
  voices: Voice[];
  answers_until: string | null;
  moments: HostMoment[];
  households: HostHousehold[];
  /** Quotas by family or circle of friends, empty without them. */
  groups: GuestGroup[];
  requests: PhoneRequest[];
  /** Households that do not know the new date, the new place or the cancellation yet. */
  to_warn: number;
}
