import { useEffect, useState } from "react";
import { pickTranslated, translateTexts } from "../api/translateApi";

/**
 * Traduce un elenco di testi utente quando la lingua dell'interfaccia
 * è diversa da quella del contenuto. Senza chiave Google il backend
 * risponde `passthrough` e qui restano i testi originali.
 */
export function useGoogleTranslate(
  texts: string[],
  target: string,
  source: string,
  enabled: boolean,
): string[] | null {
  const signature = `${target}|${source}|${enabled ? "1" : "0"}|${texts.join("\u0001")}`;
  const [value, setValue] = useState<string[] | null>(null);

  useEffect(() => {
    if (!enabled || texts.every((item) => !item.trim())) {
      setValue(null);
      return;
    }
    let cancelled = false;
    translateTexts(texts, target, source)
      .then((result) => {
        if (cancelled) return;
        const picked = pickTranslated(texts, result);
        const unchanged = picked.every((item, index) => item === texts[index]);
        setValue(unchanged ? null : picked);
      })
      .catch(() => {
        if (!cancelled) setValue(null);
      });
    return () => {
      cancelled = true;
    };
    // `signature` riassume testi, lingue e flag.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  return value;
}
