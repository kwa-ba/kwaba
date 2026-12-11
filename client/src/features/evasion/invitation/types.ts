/** A collection a listing could join (ADR-063). */
export interface InvitedCollection {
  code: string;
  name: string;
  tagline: string;
}

/** Where a listing not created yet is, and its type. */
export interface ListingPlace {
  type: string;
  city: string;
  place: string;
}

export interface Invitation {
  zone: string | null;
  collections: InvitedCollection[];
}
