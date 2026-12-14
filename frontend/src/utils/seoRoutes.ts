import { SITE_ORIGIN } from "../config/site";

export function stripLang(pathname: string): { lang: "it" | "en"; rest: string } {
  const match = pathname.match(/^\/(it|en)(?=\/|$)(.*)$/);
  if (!match) return { lang: "it", rest: pathname };
  return { lang: match[1] as "it" | "en", rest: match[2] || "/" };
}

const INDEXABLE = new Set(["/", "/pricing", "/privacy", "/terms"]);

/** Pagine marketing indicizzabili. Tutto il resto (dashboard, CV, auth) no. */
export function isIndexablePath(pathname: string): boolean {
  const { rest } = stripLang(pathname.split("?")[0] || "/");
  const path = (rest === "" ? "/" : rest).replace(/\/$/, "") || "/";
  return INDEXABLE.has(path);
}

export function isPublicCvPath(pathname: string): boolean {
  return /^\/u\/[^/]+\/?$/.test(pathname) || /^\/[a-z]{2}\/cv\/[^/]+\/?$/.test(pathname);
}

export function canonicalUrl(pathname: string): string {
  const clean = (pathname.split("?")[0] || "/").replace(/\/+$/, "") || "/";
  if (clean === "/") return `${SITE_ORIGIN}/it`;
  return `${SITE_ORIGIN}${clean}`;
}

export function alternateUrls(pathname: string): { it: string; en: string } {
  const { rest } = stripLang(pathname.split("?")[0] || "/");
  const suffix = rest === "/" ? "" : rest;
  return {
    it: `${SITE_ORIGIN}/it${suffix}`,
    en: `${SITE_ORIGIN}/en${suffix}`,
  };
}
