"use client";

import EncartPartenaire from "@/components/partenaires/EncartPartenaire";
import DemandeTransfert from "@/features/transferts/DemandeTransfert";

export default function TransfertPage() {
  return (
    <>
      <DemandeTransfert />
      <EncartPartenaire />
    </>
  );
}
