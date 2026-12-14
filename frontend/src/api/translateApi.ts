import api from "./cvApi";

export interface TranslateResult {
  translations: string[];
  provider: "google" | "passthrough" | string;
  target: string;
}

/** Usa la traduzione Google solo se il backend ha davvero chiamato l'API. */
export function pickTranslated(originals: string[], result: TranslateResult | null | undefined): string[] {
  if (!result || result.provider !== "google" || !Array.isArray(result.translations)) {
    return originals;
  }
  if (result.translations.length !== originals.length) {
    return originals;
  }
  return result.translations.map((item, index) =>
    typeof item === "string" && item.trim() ? item : originals[index] ?? "",
  );
}

export async function translateTexts(texts: string[], target: string, source?: string): Promise<TranslateResult> {
  const { data } = await api.post<TranslateResult>("/api/v1/translate/", {
    q: texts,
    target,
    source: source || undefined,
  });
  return data;
}
