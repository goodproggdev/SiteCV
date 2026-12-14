import { describe, expect, it } from "vitest";
import { cvToPdfBytes } from "../utils/cvPdf";
import { safeHttpUrl, socialProfileUrl } from "../utils/externalLinks";
import { hobbySalesCards, readHobbies } from "../utils/hobbySalesCards";
import { isIndexablePath, isPublicCvPath } from "../utils/seoRoutes";

describe("hobby sales cards", () => {
  it("turns a known hobby into a card and leaves unknown hobbies untitled as offers", () => {
    const cards = hobbySalesCards(["corsa", "origami"], "it");
    expect(cards[0]?.title).toBe("Costanza");
    expect(cards[1]?.title).toBe("origami");
    expect(JSON.stringify(cards)).not.toMatch(/€|\$\d/);
  });

  it("reads hobbies once when the same interest is repeated", () => {
    expect(readHobbies({ hobbies: ["Scacchi", "scacchi"] })).toEqual(["Scacchi"]);
  });
});

describe("cv pdf download", () => {
  it("builds a text pdf an ATS can read", () => {
    const bytes = cvToPdfBytes({
      personal_info: { name: "Ada Lovelace" },
      skills: [{ name: "Math", level: "N/A" }],
    });
    const text = new TextDecoder().decode(bytes);
    expect(text.startsWith("%PDF")).toBe(true);
    expect(text).toContain("Ada Lovelace");
    expect(text).toContain("Math");
  });
});

describe("internal and external links", () => {
  it("builds an external profile from a handle and rejects unsafe urls", () => {
    expect(socialProfileUrl("github", "@octocat")).toBe("https://github.com/octocat");
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("#")).toBeNull();
    expect(safeHttpUrl("nordevit.it")).toBe("https://nordevit.it");
  });
});

describe("indexing", () => {
  it("indexes marketing pages and keeps the dashboard out", () => {
    expect(isIndexablePath("/it")).toBe(true);
    expect(isIndexablePath("/en/pricing")).toBe(true);
    expect(isIndexablePath("/it/dashboard")).toBe(false);
    expect(isIndexablePath("/u/ada")).toBe(false);
    expect(isPublicCvPath("/u/ada")).toBe(true);
  });
});
