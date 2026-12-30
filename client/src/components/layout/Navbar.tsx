"use client";

import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { Search, Menu, ArrowRight, LogIn, UserPlus, MessageCircle, Heart, CalendarCheck, User, LogOut, Home, ShieldCheck, Plane, Car, Users, Sparkles, HandHeart, ClipboardCheck, ChevronDown, UserRound, Handshake, Ticket } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "next-auth/react";
import { signOutAndForget } from "@/lib/sign-out";
import { compterNonLus } from "@/features/messaging";
import { useProfilsPartenaire } from "@/features/mobilite";
import { accesEspaceHote, useMoi } from "@/features/users";
import { usePolling } from "@/lib/usePolling";
import { useTranslations } from "next-intl";
import { cn, initials } from "@/lib/utils";
import Logo from "@/components/layout/Logo";
import MobileDrawer, { DrawerItem } from "@/components/layout/MobileDrawer";
import SelecteurLangue from "@/components/layout/SelecteurLangue";
import ThemeSelector from "@/components/layout/ThemeSelector";
import { MentionDevise, SelecteurDevise } from "@/components/layout/Devise";
import { ChampDestination } from "@/features/hebergements";
import { filtrerLiens, useReglagesSite } from "@/lib/site";

const UNREAD_POLL_INTERVAL_MS = 10_000;

// Links of the full bar (from 1280 px); every page is also in the menu (below 1280 px) and in the footer
const NAV_LINKS = [
  { href: "/recherche", label: "hebergements" },
  { href: "/evenements", label: "evenements" },
  { href: "/decouvrir", label: "experiences" },
  { href: "/transfert", label: "transferts" },
  { href: "/together", label: "together" },
  { href: "/give", label: "give" },
];

// Partner menu: hosts, car owners and drivers. An account already registered in a role sees its space instead.
const CHEMINS_PARTENAIRE = ["/hote", "/auto", "/chauffeur", "/partenaire"];

type LienPartenaire = { href: string; label: string; texte: string; icon: typeof Home };

function useLiensPartenaire(isHost: boolean, labelHote: string, connecte: boolean): { liens: LienPartenaire[]; inscrit: boolean } {
  const t = useTranslations("nav");
  const { data: profils } = useProfilsPartenaire(connecte);
  const proprietaire = !!profils?.proprietaire;
  const chauffeur = !!profils?.chauffeur;
  return {
    inscrit: isHost || proprietaire || chauffeur,
    liens: [
      isHost
        ? { href: "/hote/espace", label: labelHote, texte: t("partenaireLogementEspace"), icon: Home }
        : { href: "/hote", label: t("partenaireLogement"), texte: t("partenaireLogementTexte"), icon: Home },
      proprietaire
        ? { href: "/auto/espace", label: t("espaceProprietaire"), texte: t("espaceProprietaireTexte"), icon: Car }
        : { href: "/auto/inscription", label: t("partenaireVoiture"), texte: t("partenaireVoitureTexte"), icon: Car },
      chauffeur
        ? { href: "/chauffeur/espace", label: t("espaceChauffeur"), texte: t("espaceChauffeurTexte"), icon: UserRound }
        : { href: "/chauffeur/inscription", label: t("partenaireChauffeur"), texte: t("partenaireChauffeurTexte"), icon: UserRound },
    ],
  };
}

function MenuPartenaire({ liens, inscrit }: { liens: LienPartenaire[]; inscrit: boolean }) {
  const t = useTranslations("nav");
  const pathname = usePathname();
  const [ouvert, setOuvert] = useState(false);
  const racine = useRef<HTMLDivElement>(null);
  const bouton = useRef<HTMLButtonElement>(null);
  const actif = CHEMINS_PARTENAIRE.some((c) => pathname === c || pathname.startsWith(`${c}/`));

  useEffect(() => {
    if (!ouvert) return;
    const clic = (e: MouseEvent) => {
      if (!racine.current?.contains(e.target as Node)) setOuvert(false);
    };
    const touche = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOuvert(false);
        bouton.current?.focus();
      }
    };
    document.addEventListener("mousedown", clic);
    document.addEventListener("keydown", touche);
    return () => {
      document.removeEventListener("mousedown", clic);
      document.removeEventListener("keydown", touche);
    };
  }, [ouvert]);

  return (
    <div ref={racine} className="relative">
      <button
        ref={bouton}
        type="button"
        onClick={() => setOuvert((o) => !o)}
        aria-expanded={ouvert}
        aria-controls="menu-partenaire"
        className={cn("flex items-center gap-1 text-sm font-semibold whitespace-nowrap rounded-full px-3 py-1.5 border transition-colors",
          actif || ouvert ? "border-primary text-brand bg-primary/5" : "border-primary/30 text-brand hover:border-primary hover:bg-primary/5")}
      >
        {t(inscrit ? "espacePartenaire" : "devenirPartenaire")}
        <ChevronDown size={14} className={cn("transition-transform", ouvert && "rotate-180")} />
      </button>
      {ouvert && (
        <div id="menu-partenaire" className="absolute right-0 top-full mt-3 w-80 rounded-2xl bg-surface border border-gray-100 shadow-xl p-2 z-50">
          <ul>
            {liens.map(({ href, label, texte, icon: Icon }) => (
              <li key={href}>
                <Link href={href} onClick={() => setOuvert(false)} className="flex items-start gap-3 rounded-xl p-3 hover:bg-gray-50 transition-colors">
                  <span className="w-10 h-10 rounded-xl bg-primary/10 text-brand flex items-center justify-center shrink-0">
                    <Icon size={20} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-bold text-dark">{label}</span>
                    <span className="block text-xs text-gray-500">{texte}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <Link href="/partenaire" onClick={() => setOuvert(false)} className="mt-1 flex items-center justify-between rounded-xl px-3 py-2.5 text-xs font-bold text-brand hover:bg-primary/5">
            {t("partenaireTout")}
            <ArrowRight size={14} />
          </Link>
        </div>
      )}
    </div>
  );
}

function SearchForm({ onDone, className, focus }: { onDone?: () => void; className?: string; focus?: boolean }) {
  const router = useRouter();
  const t = useTranslations("nav");
  const [q, setQ] = useState("");
  const champ = useRef<HTMLInputElement>(null);

  // Field already present but hidden (CSS): autoFocus would not apply, the cursor is placed on opening
  useEffect(() => {
    if (focus) champ.current?.focus();
  }, [focus]);

  const aller = (ville: string) => {
    const city = ville.trim();
    router.push(city ? `/recherche?city=${encodeURIComponent(city)}` : "/recherche");
    setQ("");
    onDone?.();
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    aller(q);
  };

  return (
    <form method="post" onSubmit={submit} role="search" className={cn("relative w-full flex items-center bg-surface border border-gray-200 rounded-full py-1.5 pl-4 pr-1.5 shadow-xs hover:shadow-sm transition-shadow", className)}>
      <Search size={18} className="text-gray-400 shrink-0 mr-3" />
      <ChampDestination
        type="search"
        value={q}
        onChange={setQ}
        onVille={(ville) => aller(ville)}
        onLogement={() => { setQ(""); onDone?.(); }}
        placeholder={t("rechercherVille")}
        ariaLabel={t("rechercherDestination")}
        inputRef={champ}
        className="w-full"
        inputClassName="w-full bg-transparent border-none text-base md:text-sm text-dark outline-hidden placeholder:text-gray-400"
        listeClassName="-left-12 -right-1.5"
      />
      <button type="submit" aria-label={t("lancerRecherche")} className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-white shrink-0 hover:bg-primary-600 transition-colors ml-2">
        <ArrowRight size={16} />
      </button>
    </form>
  );
}

export default function Navbar() {
  const pathname = usePathname();
  const t = useTranslations("nav");
  const tRoles = useTranslations("roles");
  const [mobileOpen, setMobileOpen] = useState(false);
  // Screens from 1280 to 1535 px: the bar has no room for a readable search field next to the links;
  // a magnifier opens the full-width search under the bar (always shown below 1280 px)
  const [rechercheOuverte, setRechercheOuverte] = useState(false);
  const { data: session, status } = useSession();
  const authenticated = status === "authenticated" && !!session && !session.error;

  const [unread, setUnread] = useState(0);
  const fetchUnread = useCallback(async () => {
    setUnread(await compterNonLus());
  }, []);

  // Refreshed at every page change (the badge goes down as soon as a thread is read),
  // then every 10 s and when the window gets the focus back
  useEffect(() => {
    if (!authenticated) {
      setUnread(0);
      return;
    }
    fetchUnread().catch(() => {});
  }, [authenticated, pathname, fetchUnread]);

  usePolling(fetchUnread, UNREAD_POLL_INTERVAL_MS, authenticated);

  // Closes the mobile menu at every navigation (the panel handles the scroll lock itself)
  useEffect(() => {
    setMobileOpen(false);
    setRechercheOuverte(false);
  }, [pathname]);

  const { data: me } = useMoi(!!session);
  const role = me?.role ?? session?.user?.role ?? "voyageur";
  const roleLabel = tRoles(role);
  const isHost = me ? accesEspaceHote(me) : role === "hote" || role === "admin";
  // Still a traveller: a candidate sees their application, not a host space
  const labelHote = me?.candidature_hote === "ouverte" ? t("maCandidature") : t("espaceHote");
  const isAdmin = session?.user?.role === "admin";
  // Field agents' space: open to agents and administrators (served outside the language routes)
  const isAgent = session?.user?.role === "agent" || isAdmin;
  const modules = useReglagesSite().data?.modules;
  const liensBarre = filtrerLiens(NAV_LINKS, modules);
  const liensMobile = <T extends { href: string }>(liens: T[]) => filtrerLiens(liens, modules);
  const partenaire = useLiensPartenaire(isHost, labelHote, authenticated);

  return (
    <header className="sticky top-0 z-50 bg-background/95 backdrop-blur-sm border-b border-gray-100 shadow-xs">
      <div className="max-w-7xl 2xl:max-w-[1536px] mx-auto px-4 sm:px-6 h-16 md:h-20 flex items-center justify-between gap-4 lg:gap-6">
        <Logo />

        {/* Field built into the bar only when it has room to be readable (≥ 1536 px) */}
        <div className="hidden 2xl:flex flex-1 min-w-[280px] max-w-md mx-auto">
          <SearchForm />
        </div>

        {/* Full bar only from 1280 px: below, links, language, currency and account did not fit (the page became
            wider than the screen on tablets and small laptops) and are in the menu */}
        <div className="hidden xl:flex items-center gap-5 2xl:gap-6">
          <button
            type="button" onClick={() => setRechercheOuverte((o) => !o)}
            aria-expanded={rechercheOuverte} aria-controls="recherche-barre" aria-label={t("rechercherDestination")}
            className={cn("hidden xl:flex 2xl:hidden w-10 h-10 rounded-full items-center justify-center border transition-colors",
              rechercheOuverte ? "border-primary text-brand bg-primary/5" : "border-gray-200 text-dark hover:border-primary hover:text-brand")}
          >
            <Search size={18} />
          </button>

          <nav className="flex items-center gap-4 2xl:gap-5" aria-label={t("navigationPrincipale")}>
            {liensBarre.map(({ href, label }) => (
              <Link
                key={href}
                href={href}
                className={cn("text-sm font-medium transition-colors whitespace-nowrap",
                  pathname.startsWith(href) ? "text-brand" : "text-dark hover:text-brand")}
              >
                {t(label)}
              </Link>
            ))}
            <MenuPartenaire liens={partenaire.liens} inscrit={partenaire.inscrit} />
          </nav>

          <SelecteurLangue />
          <SelecteurDevise />

          <div className="w-px h-6 bg-gray-200" />

          <div className="flex items-center gap-3">
            {authenticated ? (
              <>
                {isAgent && (
                  // Icon only: with their labels, these two buttons never fit in the bar next to the links (the icon keeps its name)
                  <Link href="/agent" aria-label={t("espaceAgent")} title={t("espaceAgent")} className="flex items-center text-xs font-bold text-white bg-primary rounded-full px-3 py-1.5 hover:bg-primary/90">
                    <ClipboardCheck size={14} />
                  </Link>
                )}
                {isAdmin && (
                  <Link href="/backoffice" aria-label="Back-office" title="Back-office" className="flex items-center text-xs font-bold text-dark border border-gray-200 rounded-full px-3 py-1.5 hover:border-primary hover:text-brand">
                    <ShieldCheck size={14} />
                  </Link>
                )}
                <Link href="/messages" className="relative p-2 text-gray-500 hover:text-brand transition-colors" aria-label={unread ? t("messagesNonLus", { nombre: unread }) : t("messages")}>
                  <MessageCircle size={20} />
                  {unread > 0 && (
                    <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 bg-red-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center border-2 border-surface">
                      {unread > 9 ? "9+" : unread}
                    </span>
                  )}
                </Link>
                <Link href="/profil" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
                  <div className="text-right hidden min-[1700px]:block">
                    <p className="text-xs font-bold text-dark leading-tight max-w-[140px] truncate">{session.user?.name ?? t("monProfil")}</p>
                    <p className="text-[10px] text-gray-500">{roleLabel}</p>
                  </div>
                  <Avatar size="w-9 h-9" image={session?.user?.image} name={session?.user?.name} />
                </Link>
              </>
            ) : status !== "loading" ? (
              <>
                <Link href={`/login?callbackUrl=${encodeURIComponent(pathname)}`} className="flex items-center gap-1.5 text-sm font-medium text-dark hover:text-brand transition-colors whitespace-nowrap">
                  <LogIn size={16} />
                  {t("seConnecter")}
                </Link>
                <Link href="/register" className="flex items-center gap-1.5 bg-primary text-white text-sm font-bold px-4 py-2 rounded-full hover:bg-primary/90 transition-colors shadow-xs whitespace-nowrap">
                  <UserPlus size={15} />
                  {t("sInscrire")}
                </Link>
              </>
            ) : (
              <div className="w-24 h-9 rounded-full skeleton" />
            )}
          </div>
        </div>

        <div className="flex xl:hidden items-center gap-1">
          {authenticated && (
            <Link href="/messages" className="relative zone-tactile p-2 text-dark" aria-label={t("messages")}>
              <MessageCircle size={22} />
              {unread > 0 && <span className="absolute top-1 right-1 w-2.5 h-2.5 bg-red-500 rounded-full border-2 border-surface" />}
            </Link>
          )}
          <button className="relative zone-tactile p-2 text-dark" onClick={() => setMobileOpen(true)} aria-expanded={mobileOpen} aria-haspopup="dialog" aria-label={t("ouvrirMenu")}>
            <Menu size={24} />
          </button>
        </div>
      </div>

      {/* Search under the bar: always from 768 to 1279 px, on demand (magnifier) from 1280 to 1535 px */}
      <div id="recherche-barre" className={cn("hidden md:block xl:hidden px-6 pb-3", rechercheOuverte && "xl:block 2xl:hidden")}>
        <div className="max-w-2xl mx-auto">
          <SearchForm focus={rechercheOuverte} onDone={() => setRechercheOuverte(false)} />
        </div>
      </div>

      <MobileDrawer open={mobileOpen} onClose={() => setMobileOpen(false)} label={t("menu")} header={<Logo size="sm" />}>
        <DrawerItem>
          <SearchForm onDone={() => setMobileOpen(false)} className="bg-gray-50" />
        </DrawerItem>

        {authenticated && (
          <DrawerItem className="mt-5">
            <Link href="/profil" className="flex items-center gap-3 p-3 rounded-2xl bg-light-muted">
              <Avatar size="w-11 h-11" image={session?.user?.image} name={session?.user?.name} />
              <div className="min-w-0">
                <p className="text-sm font-bold text-dark truncate">{session.user?.name ?? t("monProfil")}</p>
                <p className="text-xs text-gray-500">{roleLabel}</p>
              </div>
            </Link>
          </DrawerItem>
        )}

        {/* Agents come here to work: their space at the top of the menu */}
        {isAgent && (
          <DrawerItem className="mt-3">
            <Link href="/agent" onClick={() => setMobileOpen(false)}
              className="flex items-center justify-center gap-2 py-3 rounded-xl bg-primary text-white text-[15px] font-bold">
              <ClipboardCheck size={18} /> {t("espaceAgent")}
            </Link>
          </DrawerItem>
        )}

        <nav className="mt-4 space-y-1" aria-label={t("navigationMobile")}>
          {liensMobile([
            { href: "/", label: t("accueil"), icon: Home },
            { href: "/recherche", label: t("hebergements"), icon: Search },
            { href: "/evenements", label: t("evenements"), icon: Ticket },
            { href: "/decouvrir", label: t("experiences"), icon: ArrowRight },
            { href: "/transfert", label: t("transfertAeroport"), icon: Plane },
            { href: "/location", label: t("location"), icon: Car },
            { href: "/together", label: t("voyagerAPlusieurs"), icon: Users },
            { href: "/concierge", label: t("conciergeIA"), icon: Sparkles },
            { href: "/give", label: t("faireUnDon"), icon: HandHeart },
            ...(authenticated
              ? [
                  { href: "/profil/reservations", label: t("mesReservations"), icon: CalendarCheck },
                  { href: "/favoris", label: t("mesFavoris"), icon: Heart },
                  { href: "/messages", label: unread ? `${t("messages")} (${unread})` : t("messages"), icon: MessageCircle },
                  { href: "/profil", label: t("monProfil"), icon: User },
                ]
              : []),
            ...(isAdmin ? [{ href: "/backoffice", label: "Back-office", icon: ShieldCheck }] : []),
          ]).map(({ href, label, icon: Icon }) => (
            <DrawerItem key={href + label}>
              <Link
                href={href}
                onClick={() => setMobileOpen(false)}
                className={cn("flex items-center gap-3 px-3 py-3 rounded-xl text-[15px] font-medium transition-colors", pathname === href ? "bg-primary/10 text-brand" : "text-dark hover:bg-gray-50")}
              >
                <Icon size={18} className="text-brand" />
                {label}
              </Link>
            </DrawerItem>
          ))}
        </nav>

        {/* Partners: hosts, car owners and drivers */}
        <DrawerItem className="mt-4 rounded-2xl bg-primary/5 border border-primary/15 p-2">
          <p className="flex items-center gap-2 px-2 pt-1 pb-2 text-xs font-bold uppercase tracking-wide text-brand">
            <Handshake size={15} /> {t(partenaire.inscrit ? "espacePartenaire" : "devenirPartenaire")}
          </p>
          {partenaire.liens.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} onClick={() => setMobileOpen(false)}
              className={cn("flex items-center gap-3 px-3 py-3 rounded-xl text-[15px] font-medium transition-colors", pathname === href ? "bg-primary/10 text-brand" : "text-dark hover:bg-surface")}>
              <Icon size={18} className="text-brand" />
              {label}
            </Link>
          ))}
          <Link href="/partenaire" onClick={() => setMobileOpen(false)} className="flex items-center gap-1 px-3 pt-1 pb-2 text-xs font-bold text-brand">
            {t("partenaireTout")} <ArrowRight size={13} />
          </Link>
        </DrawerItem>

        <DrawerItem className="mt-4 flex flex-wrap gap-2">
          <SelecteurLangue complet />
          <SelecteurDevise complet />
          <MentionDevise className="w-full" />
          <ThemeSelector full />
        </DrawerItem>

        <DrawerItem className="mt-4 pt-4 border-t border-gray-100">
          {authenticated ? (
            <button onClick={() => signOutAndForget("/")} className="w-full flex items-center justify-center gap-2 py-3 rounded-xl border border-red-100 text-red-600 text-sm font-bold">
              <LogOut size={16} /> {t("seDeconnecter")}
            </button>
          ) : (
            <div className="flex flex-col gap-3">
              <Link href={`/login?callbackUrl=${encodeURIComponent(pathname)}`} onClick={() => setMobileOpen(false)} className="w-full text-center py-3 rounded-xl border border-gray-200 text-sm font-bold text-dark hover:bg-gray-50 transition-colors">
                {t("seConnecter")}
              </Link>
              <Link href="/register" onClick={() => setMobileOpen(false)} className="w-full text-center py-3 rounded-xl bg-primary text-white text-sm font-bold hover:bg-primary/90 transition-colors">
                {t("creerCompte")}
              </Link>
            </div>
          )}
        </DrawerItem>
      </MobileDrawer>
    </header>
  );
}

function Avatar({ size, image, name }: { size: string; image?: string | null; name?: string | null }) {
  return (
    <div className={cn("rounded-full bg-primary/10 overflow-hidden border border-primary/20 flex items-center justify-center shrink-0", size)}>
      {image ? (
        <img src={image} alt="" className="w-full h-full object-cover" />
      ) : (
        <span className="text-brand font-bold text-sm">{initials(name)}</span>
      )}
    </div>
  );
}
