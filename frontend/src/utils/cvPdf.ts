import { readEducationList, readSkillsList, readWorkExperienceList } from "./cvTemplateLists";
import { readHero, readPersonalInfo } from "./cvPublicTemplateData";
import { readHobbies } from "./hobbySalesCards";

function pdfEscape(value: string): string {
  let out = "";
  const normalized = value.replace(/[–—]/g, "-").replace(/[“”]/g, '"').replace(/[‘’]/g, "'");
  for (const char of normalized) {
    const code = char.charCodeAt(0);
    if (char === "\\") out += "\\\\";
    else if (char === "(") out += "\\(";
    else if (char === ")") out += "\\)";
    else if (code >= 32 && code <= 126) out += char;
    else if (code >= 160 && code <= 255) out += `\\${code.toString(8).padStart(3, "0")}`;
    else if (code === 224) out += "\\340";
    else if (code === 232) out += "\\350";
    else if (code === 233) out += "\\351";
    else if (code === 236) out += "\\354";
    else if (code === 242) out += "\\362";
    else if (code === 249) out += "\\371";
    else out += "?";
  }
  return out;
}

function wrap(text: string, width = 88): string[] {
  const words = text.replace(/\s+/g, " ").trim().split(" ").filter(Boolean);
  if (words.length === 0) return [];
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    const next = current ? `${current} ${word}` : word;
    if (next.length > width && current) {
      lines.push(current);
      current = word;
    } else {
      current = next;
    }
  }
  if (current) lines.push(current);
  return lines;
}

function pageStream(lines: string[]): string {
  const body = lines.map((line) => `(${pdfEscape(line)}) Tj T*`).join("\n");
  return `BT\n/F1 11 Tf\n50 800 Td\n14 TL\n${body}\nET`;
}

function buildPdf(pageStreams: string[]): Uint8Array {
  const pageObjIds: number[] = [];
  const contentObjIds: number[] = [];
  let next = 3;
  for (let index = 0; index < pageStreams.length; index += 1) {
    pageObjIds.push(next);
    next += 1;
    contentObjIds.push(next);
    next += 1;
  }
  const fontId = next;
  const objects = new Map<number, string>();
  objects.set(1, "<< /Type /Catalog /Pages 2 0 R >>");
  objects.set(2, `<< /Type /Pages /Kids [${pageObjIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pageStreams.length} >>`);
  pageStreams.forEach((stream, index) => {
    const pageId = pageObjIds[index]!;
    const contentId = contentObjIds[index]!;
    objects.set(
      pageId,
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents ${contentId} 0 R /Resources << /Font << /F1 ${fontId} 0 R >> >> >>`,
    );
    objects.set(contentId, `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });
  objects.set(fontId, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>");

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  for (let id = 1; id <= fontId; id += 1) {
    offsets[id] = pdf.length;
    pdf += `${id} 0 obj\n${objects.get(id)}\nendobj\n`;
  }
  const xref = pdf.length;
  pdf += `xref\n0 ${fontId + 1}\n`;
  pdf += "0000000000 65535 f \n";
  for (let id = 1; id <= fontId; id += 1) {
    pdf += `${String(offsets[id]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${fontId + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return new TextEncoder().encode(pdf);
}

/** Testo del CV in una colonna, adatto a un parser ATS. */
export function cvPdfLines(raw: Record<string, unknown>): string[] {
  const hero = readHero(raw);
  const contact = readPersonalInfo(raw);
  const lines: string[] = [];
  const pushBlock = (title: string, rows: string[]) => {
    if (rows.length === 0) return;
    if (lines.length) lines.push("");
    lines.push(title);
    rows.forEach((row) => lines.push(...wrap(row)));
  };

  if (hero.name) lines.push(...wrap(hero.name));
  if (hero.subtitle) lines.push(...wrap(hero.subtitle));
  const contacts = [contact.workEmail, contact.personalEmail, contact.workNumber].filter(Boolean);
  if (contacts.length) lines.push(...wrap(contacts.join(" | ")));

  const summary = [hero.aboutWho, hero.aboutDetails].filter(Boolean).join(" ");
  pushBlock("PROFILO", summary ? wrap(summary) : []);
  pushBlock(
    "ESPERIENZA",
    readWorkExperienceList(raw)
      .filter((item) => item.period || item.title || item.subtitle)
      .map((item) => [item.period, item.title, item.subtitle].filter(Boolean).join(" — ")),
  );
  pushBlock(
    "FORMAZIONE",
    readEducationList(raw)
      .filter((item) => item.period || item.title || item.subtitle)
      .map((item) => [item.period, item.title, item.subtitle].filter(Boolean).join(" — ")),
  );
  pushBlock(
    "COMPETENZE",
    readSkillsList(raw).map((item) => item.name).filter(Boolean),
  );
  pushBlock("INTERESSI", readHobbies(raw));
  return lines.length ? lines : ["CV"];
}

export function cvToPdfBytes(raw: Record<string, unknown>): Uint8Array {
  const lines = cvPdfLines(raw);
  const pages: string[][] = [];
  for (let index = 0; index < lines.length; index += 48) {
    pages.push(lines.slice(index, index + 48));
  }
  return buildPdf(pages.map((page) => pageStream(page)));
}

export function cvPdfFilename(name: string): string {
  const slug = name
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return `${slug || "cv"}.pdf`;
}

export function downloadCvPdf(raw: Record<string, unknown>): void {
  const hero = readHero(raw);
  const bytes = cvToPdfBytes(raw);
  const blob = new Blob([bytes], { type: "application/pdf" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = cvPdfFilename(hero.name || "cv");
  anchor.click();
  URL.revokeObjectURL(url);
}
