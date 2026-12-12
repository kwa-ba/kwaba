"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import Visionneuse from "@/components/ui/Visionneuse";

/** Photos to compare with what the agent sees on site: a scrolling row of thumbnails, and a tap opens the full-screen
 * viewer, to go from one photo to the next without leaving the sheet. Used for the listing and its products. */
export default function GaleriePhotos({ photos, nom, legende }: {
  photos: string[];
  /** Read by screen readers: « <nom>, photo 2 » */
  nom: string;
  legende?: (url: string) => string | undefined;
}) {
  const tVisionneuse = useTranslations("visionneuse");
  const [agrandie, setAgrandie] = useState<number | null>(null);

  return (
    <>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {photos.map((url, i) => (
          <button key={url} type="button" onClick={() => setAgrandie(i)} className="group shrink-0 text-left cursor-zoom-in focus-visible:outline-hidden"
            aria-label={tVisionneuse("agrandir", { photo: `${nom}, photo ${i + 1}` })}>
            {/* Focus drawn inside the thumbnail: the scrolling row cuts what is outside */}
            <img src={url} alt="" className="w-32 h-24 object-cover rounded-lg group-focus-visible:outline-solid group-focus-visible:outline-[3px] group-focus-visible:outline-offset-[-3px] group-focus-visible:outline-primary" />
            {legende?.(url) && <span className="block text-xs text-gray-600 mt-1">{legende(url)}</span>}
          </button>
        ))}
      </div>
      {agrandie !== null && (
        <Visionneuse photos={photos} depart={agrandie} nom={nom} legende={legende} onClose={() => setAgrandie(null)} />
      )}
    </>
  );
}
