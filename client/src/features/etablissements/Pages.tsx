"use client";

import { Suspense } from "react";
import Annonces from "./Annonces";
import CadrePro, { type Onglet } from "./CadrePro";
import Canaux from "./Canaux";
import Equipe from "./Equipe";
import Reception from "./Reception";
import Releves from "./Releves";
import TableauDeBord from "./TableauDeBord";

/** The frame reads ?e= (useSearchParams): a Suspense boundary keeps the rest of the page static. */
function Page({ onglet }: { onglet: Onglet }) {
  return (
    <Suspense fallback={<div className="max-w-6xl mx-auto px-4 sm:px-6 py-8"><div className="h-64 skeleton rounded-3xl" /></div>}>
      <CadrePro onglet={onglet}>
        {(etablissement) => onglet === "tableau" ? <TableauDeBord etablissement={etablissement} />
          : onglet === "reception" ? <Reception etablissement={etablissement} />
            : onglet === "annonces" ? <Annonces etablissement={etablissement} />
              : onglet === "canaux" ? <Canaux etablissement={etablissement} />
                : onglet === "releves" ? <Releves etablissement={etablissement} /> : <Equipe etablissement={etablissement} />}
      </CadrePro>
    </Suspense>
  );
}

export function PageTableau() {
  return <Page onglet="tableau" />;
}

export function PageReception() {
  return <Page onglet="reception" />;
}

export function PageAnnonces() {
  return <Page onglet="annonces" />;
}

export function PageCanaux() {
  return <Page onglet="canaux" />;
}

export function PageReleves() {
  return <Page onglet="releves" />;
}

export function PageEquipe() {
  return <Page onglet="equipe" />;
}
