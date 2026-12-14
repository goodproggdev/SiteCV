export interface SalesCard {
  hobby: string;
  title: string;
  pitch: string;
}

type Lang = "it" | "en";

const ANGLES: Record<string, Record<Lang, { title: string; pitch: string }>> = {
  corsa: {
    it: { title: "Costanza", pitch: "La corsa allena obiettivi lunghi e il ritmo con cui li porti a termine." },
    en: { title: "Consistency", pitch: "Running trains long goals and the pace you use to finish them." },
  },
  fotografia: {
    it: { title: "Occhio per il dettaglio", pitch: "La fotografia è il modo in cui noti ciò che gli altri saltano." },
    en: { title: "An eye for detail", pitch: "Photography is how you notice what other people skip." },
  },
  musica: {
    it: { title: "Ascolto", pitch: "La musica tiene allenati timing, collaborazione e ascolto." },
    en: { title: "Listening", pitch: "Music keeps timing, collaboration, and listening in practice." },
  },
  cucina: {
    it: { title: "Cura del risultato", pitch: "In cucina conti i passaggi e consegni qualcosa che si può giudicare." },
    en: { title: "Care for the result", pitch: "Cooking means following the steps and delivering something people can judge." },
  },
  viaggi: {
    it: { title: "Adattamento", pitch: "Viaggiare ti mette in contesti nuovi e ti fa trovare una strada lo stesso." },
    en: { title: "Adaptability", pitch: "Travel puts you in new settings and you still find a way through." },
  },
  scacchi: {
    it: { title: "Decisioni in sequenza", pitch: "Gli scacchi sono pratica di conseguenze: una mossa cambia le successive." },
    en: { title: "Decisions in sequence", pitch: "Chess is practice with consequences: one move changes the next." },
  },
  volontariato: {
    it: { title: "Responsabilità verso gli altri", pitch: "Il volontariato mostra che ti prendi un impegno anche senza un titolo." },
    en: { title: "Responsibility to others", pitch: "Volunteering shows you take on a commitment even without a job title." },
  },
  lettura: {
    it: { title: "Approfondimento", pitch: "Leggere è come resti aggiornato prima di avere una risposta pronta." },
    en: { title: "Depth", pitch: "Reading is how you get oriented before you give an answer." },
  },
  calcio: {
    it: { title: "Gioco di squadra", pitch: "Il calcio è ruolo, passaggio e risultato che non dipende solo da te." },
    en: { title: "Team play", pitch: "Football is role, pass, and a result that does not depend on you alone." },
  },
  yoga: {
    it: { title: "Concentrazione", pitch: "Lo yoga è pratica regolare di attenzione, non un evento isolato." },
    en: { title: "Focus", pitch: "Yoga is regular practice of attention, not a one-off event." },
  },
  ciclismo: {
    it: { title: "Resistenza", pitch: "Il ciclismo misura la distanza in allenamenti, non in uno scatto solo." },
    en: { title: "Stamina", pitch: "Cycling measures distance in training sessions, not in a single push." },
  },
  videogiochi: {
    it: { title: "Sistemi e feedback", pitch: "I videogiochi ti abituano a regole, feedback rapido e miglioramento." },
    en: { title: "Systems and feedback", pitch: "Games get you used to rules, fast feedback, and improvement." },
  },
  trekking: {
    it: { title: "Preparazione", pitch: "Il trekking premia chi prepara il percorso prima di partire." },
    en: { title: "Preparation", pitch: "Hiking rewards the person who prepares the route before starting." },
  },
  pittura: {
    it: { title: "Punto di vista", pitch: "Dipingere è scegliere cosa tenere e cosa lasciare fuori dal quadro." },
    en: { title: "Point of view", pitch: "Painting is choosing what stays in the frame and what stays out." },
  },
  scrittura: {
    it: { title: "Chiarezza", pitch: "Scrivere ti obbliga a mettere un'idea in parole che un altro può seguire." },
    en: { title: "Clarity", pitch: "Writing forces an idea into words another person can follow." },
  },
};

const ALIASES: Record<string, string> = {
  running: "corsa",
  maratona: "corsa",
  marathon: "corsa",
  jogging: "corsa",
  photo: "fotografia",
  photography: "fotografia",
  foto: "fotografia",
  music: "musica",
  chitarra: "musica",
  piano: "musica",
  cooking: "cucina",
  cucinare: "cucina",
  travel: "viaggi",
  viaggio: "viaggi",
  viaggiare: "viaggi",
  chess: "scacchi",
  volunteering: "volontariato",
  volontario: "volontariato",
  reading: "lettura",
  libri: "lettura",
  books: "lettura",
  football: "calcio",
  soccer: "calcio",
  cycling: "ciclismo",
  bici: "ciclismo",
  bike: "ciclismo",
  gaming: "videogiochi",
  videogame: "videogiochi",
  games: "videogiochi",
  hiking: "trekking",
  escursionismo: "trekking",
  painting: "pittura",
  disegno: "pittura",
  writing: "scrittura",
  scrivere: "scrittura",
};

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" ? (value as Record<string, unknown>) : null;
}

function normalizeKey(value: string): string {
  const plain = value
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
  return ALIASES[plain] ?? plain;
}

function pushHobby(out: string[], seen: Set<string>, value: string) {
  const hobby = value.trim();
  if (!hobby) return;
  const key = normalizeKey(hobby);
  if (seen.has(key)) return;
  seen.add(key);
  out.push(hobby);
}

function collect(source: unknown, out: string[], seen: Set<string>) {
  if (typeof source === "string") {
    source.split(/[,;\n]/).forEach((part) => pushHobby(out, seen, part));
    return;
  }
  if (!Array.isArray(source)) return;
  for (const item of source) {
    if (typeof item === "string") {
      pushHobby(out, seen, item);
      continue;
    }
    const record = asRecord(item);
    const name = record ? String(record.name ?? record.title ?? "").trim() : "";
    if (name) pushHobby(out, seen, name);
  }
}

/** Hobby e interessi dal JSON del CV (`hobbies`, `interests` o `personal_info.hobbies`). */
export function readHobbies(raw: Record<string, unknown> | null | undefined): string[] {
  if (!raw) return [];
  const personal = asRecord(raw.personal_info);
  const out: string[] = [];
  const seen = new Set<string>();
  collect(raw.hobbies, out, seen);
  if (out.length === 0) collect(raw.interests, out, seen);
  if (out.length === 0 && personal) collect(personal.hobbies, out, seen);
  return out;
}

function fallback(hobby: string, lang: Lang): SalesCard {
  if (lang === "en") {
    return {
      hobby,
      title: hobby,
      pitch: `${hobby} shows up in how you work: practice, curiosity, and a point of view that is not the job title.`,
    };
  }
  return {
    hobby,
    title: hobby,
    pitch: `${hobby} entra nel modo in cui lavori: pratica, curiosità e un punto di vista che non sta nel titolo di ruolo.`,
  };
}

/** Schede commerciali: ogni hobby diventa un punto di forza leggibile da un recruiter. */
export function hobbySalesCards(hobbies: string[], lang: Lang): SalesCard[] {
  return hobbies.map((hobby) => {
    const angle = ANGLES[normalizeKey(hobby)];
    if (!angle) return fallback(hobby, lang);
    return { hobby, title: angle[lang].title, pitch: angle[lang].pitch };
  });
}
