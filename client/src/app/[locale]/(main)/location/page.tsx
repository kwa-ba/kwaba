"use client";

import EncartPartenaire from "@/components/partenaires/EncartPartenaire";
import ReserverLocation from "@/features/locations/ReserverLocation";

export default function LocationPage() {
  return (
    <>
      <ReserverLocation />
      <EncartPartenaire />
    </>
  );
}
