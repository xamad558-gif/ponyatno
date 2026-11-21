// Native-language choices (Д-38: any ISO 639 code; used to count students by
// language and pick the next explanation language, never to explain lessons).
//
// The first group follows the 2026/2027 language survey of foreign students:
// languages of the students' countries, most widespread first. Russian is left
// out on purpose: it is the language being learned.
export const SURVEY_LANGS = [
  "fr", "en", "ar", "kk", "tg", "bm", "uz", "zh", "bn", "pt", "ro", "vi", "es", "am",
  "az", "ht", "prs", "ps", "hy", "fa", "ky", "mg", "ha", "tk", "sw", "ka", "hi", "rw",
  "so", "tr", "ab", "mos", "id", "km", "lv", "my", "ne", "ja",
];

// ISO 639-1, without Russian.
const ISO_639_1 = (
  "aa ab af ak am an ar as av ay az ba be bg bi bm bn bo br bs ca ce ch co cr cs cv cy da de dv dz " +
  "ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy hz ia id ig ii " +
  "ik io is it iu ja jv ka kg ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh " +
  "mi mk ml mn mr ms mt my na nb nd ne ng nl nn nr nv ny oc oj om or os pa pl ps pt qu rm rn ro rw sa " +
  "sc sd se sg si sk sl sm sn so sq sr ss st su sv sw ta te tg th ti tk tl tn to tr ts tt ty ug uk " +
  "ur uz ve vi vo wa wo xh yi yo za zu"
).split(" ");

export const ALL_LANGS = Array.from(new Set([...SURVEY_LANGS, ...ISO_639_1]));

// Browsers do not name every code; these fill the gaps.
const KNOWN: Record<string, string> = {
  prs: "دری", mos: "Mooré", ab: "Аԥсуа", ht: "Kreyòl ayisyen", bm: "Bamanankan", tg: "Тоҷикӣ",
  ps: "پښتو", hy: "Հայերեն", ky: "Кыргызча", mg: "Malagasy", ha: "Hausa", tk: "Türkmençe",
  ka: "ქართული", rw: "Kinyarwanda", so: "Soomaali", km: "ខ្មែរ", my: "မြန်မာ", ne: "नेपाली",
};

function displayName(code: string, inLang: string): string | undefined {
  try {
    const names = new Intl.DisplayNames([inLang], { type: "language", fallback: "none" });
    // Without data for inLang the browser answers in its own language instead.
    if (names.resolvedOptions().locale.split("-")[0] !== inLang) return undefined;
    const name = names.of(code);
    return name && name !== code ? name : undefined;
  } catch {
    return undefined;
  }
}

/** The language's own name: «Bamanankan», «中文», «العربية». */
export function endonym(code: string): string {
  const own = displayName(code, code);
  return KNOWN[code] ?? (own ? own.charAt(0).toLocaleUpperCase(code) + own.slice(1) : displayName(code, "en") ?? code);
}

/** The language's name in the page language, for search and for teachers. */
export function nameIn(code: string, pageLang: string): string {
  return displayName(code, pageLang) ?? endonym(code);
}
