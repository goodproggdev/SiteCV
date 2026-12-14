import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { SITE_ORIGIN } from "../config/site";
import { alternateUrls, canonicalUrl, isIndexablePath, isPublicCvPath, stripLang } from "../utils/seoRoutes";

function upsertMeta(attribute: "name" | "property", key: string, content: string) {
  let element = document.head.querySelector(`meta[${attribute}="${key}"]`);
  if (!element) {
    element = document.createElement("meta");
    element.setAttribute(attribute, key);
    document.head.appendChild(element);
  }
  element.setAttribute("content", content);
}

function upsertLink(rel: string, href: string, hreflang?: string) {
  const selector = hreflang
    ? `link[rel="${rel}"][hreflang="${hreflang}"]`
    : `link[rel="${rel}"]:not([hreflang])`;
  let element = document.head.querySelector(selector);
  if (!element) {
    element = document.createElement("link");
    element.setAttribute("rel", rel);
    if (hreflang) element.setAttribute("hreflang", hreflang);
    document.head.appendChild(element);
  }
  element.setAttribute("href", href);
}

/**
 * Titolo, description, canonical, hreflang e robots per le pagine della SPA.
 * La CV pubblica ha i meta nel primo HTML Django e non passa di qui.
 */
export default function SeoHead() {
  const { pathname } = useLocation();
  const { t } = useTranslation();
  const { lang, rest } = stripLang(pathname);
  const indexable = isIndexablePath(pathname);
  const path = rest === "" || rest === "/" ? "home" : rest.replace(/^\//, "");

  let title = t("seo.homeTitle");
  let description = t("seo.homeDescription");
  if (path === "pricing") {
    title = t("seo.pricingTitle");
    description = t("seo.pricingDescription");
  } else if (path === "privacy") {
    title = t("seo.privacyTitle");
    description = t("seo.privacyDescription");
  } else if (path === "terms") {
    title = t("seo.termsTitle");
    description = t("seo.termsDescription");
  } else if (!indexable) {
    title = t("seo.privateTitle");
    description = t("seo.privateDescription");
  }

  const canonical = canonicalUrl(pathname);
  const alternates = alternateUrls(pathname);

  useEffect(() => {
    if (isPublicCvPath(pathname)) {
      const token = new URLSearchParams(window.location.search).get("token");
      upsertMeta("name", "robots", token ? "noindex,nofollow" : "index,follow");
      return;
    }
    document.documentElement.lang = lang;
    document.title = title;
    upsertMeta("name", "description", description);
    upsertMeta("name", "robots", indexable ? "index,follow" : "noindex,nofollow");
    upsertMeta("property", "og:title", title);
    upsertMeta("property", "og:description", description);
    upsertMeta("property", "og:url", canonical);
    upsertMeta("property", "og:type", "website");
    upsertMeta("property", "og:image", `${SITE_ORIGIN}/logo-nordev.png`);
    upsertMeta("property", "og:locale", lang === "en" ? "en_US" : "it_IT");
    upsertLink("canonical", canonical);
    upsertLink("alternate", alternates.it, "it");
    upsertLink("alternate", alternates.en, "en");
    upsertLink("alternate", alternates.it, "x-default");

    const scriptId = "nordevit-website-jsonld";
    let script = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (path === "home" && indexable) {
      if (!script) {
        script = document.createElement("script");
        script.id = scriptId;
        script.type = "application/ld+json";
        document.head.appendChild(script);
      }
      script.text = JSON.stringify({
        "@context": "https://schema.org",
        "@type": "WebSite",
        name: "Nordevit",
        url: alternates.it,
        inLanguage: ["it", "en"],
      });
    } else if (script) {
      script.remove();
    }
  }, [alternates.en, alternates.it, canonical, description, indexable, lang, path, pathname, title]);

  return null;
}
