type Language = "fr" | "en";

const UNSPLASH = "https://unsplash.com";
const PEXELS = "https://www.pexels.com";

/** Home page photos (client/public): keep the list in step with the files. */
const HOME_PHOTOS: Record<Language, string[]> = {
  fr: [
    "Cascade et falaise verdoyante", "Véhicule de safari dans la savane", "Éléphant dans les herbes dorées",
    "Famille d'éléphants dans la savane", "Éléphant sous les acacias", "Girafes dans la savane",
    "Vue aérienne d'une jetée et d'une ville côtière", "Éléphant devant le Kilimandjaro", "Éléphants devant le Kilimandjaro",
  ],
  en: [
    "Waterfall and green cliff", "Safari vehicle in the savanna", "Elephant in golden grass",
    "Elephant family in the savanna", "Elephant under acacia trees", "Giraffes in the savanna",
    "Aerial view of a jetty and a coastal city", "Elephant in front of Kilimanjaro", "Elephants in front of Kilimanjaro",
  ],
};

/** Credits of the photos, fonts and icons shipped with the site, in the legal notice ({{ site_credits }}): they
 * follow the files of the code, not the text edited in the back-office (ADR-097). */
export default function SiteCredits({ language }: { language: Language }) {
  return language === "en" ? <CreditsEn /> : <CreditsFr />;
}

function CreditsFr() {
  return (
    <ul>
      <li>Photos d&apos;illustration des logements de démonstration et des pages de connexion : <External href={UNSPLASH}>Unsplash</External>, sous la <External href={`${UNSPLASH}/license`}>licence Unsplash</External>.</li>
      <li>Photos de la page d&apos;accueil : <External href={PEXELS}>Pexels</External>, sous la <External href={`${PEXELS}/license/`}>licence Pexels</External> (usage libre, y compris commercial, sans attribution obligatoire) :
        <HomePhotos language="fr" />
      </li>
      <li>Polices Montserrat et Inter : licence SIL Open Font License.</li>
      <li>Icônes : Lucide (licence ISC) et Phosphor (licence MIT).</li>
    </ul>
  );
}

function CreditsEn() {
  return (
    <ul>
      <li>Illustration photos for demo listings and sign-in pages: <External href={UNSPLASH}>Unsplash</External>, under the <External href={`${UNSPLASH}/license`}>Unsplash licence</External>.</li>
      <li>Home page photos: <External href={PEXELS}>Pexels</External>, under the <External href={`${PEXELS}/license/`}>Pexels licence</External> (free use, including commercial, attribution not required):
        <HomePhotos language="en" />
      </li>
      <li>Montserrat and Inter fonts: SIL Open Font License.</li>
      <li>Icons: Lucide (ISC licence) and Phosphor (MIT licence).</li>
    </ul>
  );
}

function HomePhotos({ language }: { language: Language }) {
  return <ul>{HOME_PHOTOS[language].map((photo) => <li key={photo}>{photo}</li>)}</ul>;
}

function External({ href, children }: { href: string; children: React.ReactNode }) {
  return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>;
}
