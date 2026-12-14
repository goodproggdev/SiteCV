const NETWORK_BASE: Record<"linkedin" | "github" | "instagram" | "facebook" | "twitter", string> = {
  linkedin: "https://www.linkedin.com/in/",
  github: "https://github.com/",
  instagram: "https://www.instagram.com/",
  facebook: "https://www.facebook.com/",
  twitter: "https://x.com/",
};

/** URL http(s) o mailto utilizzabile. `#`, javascript: e stringhe vuote non passano. */
export function safeHttpUrl(raw: string | null | undefined): string | null {
  const value = (raw ?? "").trim();
  if (!value || value === "#" || /^javascript:/i.test(value)) return null;
  if (/^mailto:/i.test(value)) {
    return value.length > "mailto:".length ? value : null;
  }
  if (/^https?:\/\//i.test(value)) return value;
  if (/^[a-z0-9.-]+\.[a-z]{2,}(?:[/?#].*)?$/i.test(value)) return `https://${value}`;
  return null;
}

/**
 * Profilo social: accetta un URL completo oppure un handle (`nome` o `@nome`).
 * Un handle senza URL non diventa un link interno rotto.
 */
export function socialProfileUrl(
  network: keyof typeof NETWORK_BASE,
  raw: string | null | undefined,
): string | null {
  const direct = safeHttpUrl(raw);
  if (direct && !direct.startsWith("mailto:")) return direct;
  const handle = (raw ?? "").trim().replace(/^@/, "");
  if (!handle || handle === "#" || /[/?#\s]/.test(handle) || !/^[\w.-]+$/.test(handle)) return null;
  return NETWORK_BASE[network] + encodeURIComponent(handle);
}
