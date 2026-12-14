/** Origine canonica del sito marketing (sitemap, canonical, Open Graph). */
const viteEnv = import.meta.env as { VITE_SITE_URL?: string; VITE_LINKEDIN_COMPANY_URL?: string; VITE_DEFAULT_DOCUMENT_TITLE?: string } | undefined;

export const SITE_ORIGIN =
  viteEnv?.VITE_SITE_URL?.trim().replace(/\/$/, "") || "https://nordevit.it";

/** URL pagina LinkedIn aziendale (footer). Default: home LinkedIn. */
export const LINKEDIN_COMPANY_URL =
  viteEnv?.VITE_LINKEDIN_COMPANY_URL?.trim() || "https://www.linkedin.com/";

/** Titolo documento quando si esce dalla pagina CV pubblica. */
export const DEFAULT_DOCUMENT_TITLE =
  viteEnv?.VITE_DEFAULT_DOCUMENT_TITLE?.trim() || "Nordevit";

export function publicCvAbsoluteUrl(slug: string): string {
  if (typeof window === "undefined") {
    return `/u/${slug}`;
  }
  return `${window.location.origin}/u/${slug}`;
}

/** Profilo LinkedIn (utente loggato) — modifica contatti / siti web. */
export const LINKEDIN_PROFILE_CONTACT_EDIT =
  "https://www.linkedin.com/in/me/edit/forms/contact-info/";
