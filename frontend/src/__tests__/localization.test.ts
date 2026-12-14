import { afterEach, describe, expect, it } from "vitest";
import { pickTranslated } from "../api/translateApi";
import { detectPreferredLanguage } from "../utils/localizedPath";

describe("detectPreferredLanguage", () => {
  const originalLanguage = window.navigator.language;
  const originalLanguages = window.navigator.languages;

  afterEach(() => {
    localStorage.removeItem("i18nextLng");
    Object.defineProperty(window.navigator, "language", { value: originalLanguage, configurable: true });
    Object.defineProperty(window.navigator, "languages", { value: originalLanguages, configurable: true });
  });

  it("prefers the language saved in the browser", () => {
    localStorage.setItem("i18nextLng", "en");
    Object.defineProperty(window.navigator, "language", { value: "it-IT", configurable: true });
    expect(detectPreferredLanguage()).toBe("en");
  });

  it("reads navigator.language when nothing is stored", () => {
    localStorage.removeItem("i18nextLng");
    Object.defineProperty(window.navigator, "language", { value: "en-GB", configurable: true });
    Object.defineProperty(window.navigator, "languages", { value: ["en-GB", "it"], configurable: true });
    expect(detectPreferredLanguage()).toBe("en");
  });

  it("falls back to Italian for unsupported browser languages", () => {
    localStorage.removeItem("i18nextLng");
    Object.defineProperty(window.navigator, "language", { value: "fr-FR", configurable: true });
    Object.defineProperty(window.navigator, "languages", { value: ["fr-FR"], configurable: true });
    expect(detectPreferredLanguage()).toBe("it");
  });
});

describe("pickTranslated", () => {
  it("keeps the original strings unless Google actually translated them", () => {
    expect(pickTranslated(["Ciao"], { translations: ["Ciao"], provider: "passthrough", target: "en" })).toEqual([
      "Ciao",
    ]);
    expect(pickTranslated(["Ciao"], { translations: ["Hello"], provider: "google", target: "en" })).toEqual(["Hello"]);
  });
});
