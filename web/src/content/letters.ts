// The 33 letters shown before unit 1 and kept as a reference page.
// Each letter has one picture word. Most words come from the course itself,
// so the student meets them again in the lessons; the rest are common
// alphabet words. Ы Ь Ъ Й Щ begin no common word, so their word holds the
// letter inside it (`at`). `lesson` is the unit 1 lesson that teaches the letter.

export type Pos = "start" | "middle" | "end";

export interface Letter {
  upper: string;
  lower: string;
  word: string;          // stressed, as the student sees it
  key: string;           // picture file: /alphabet/<key>.jpg
  at: Pos;
  lesson: number;        // bukvy_<lesson>
  meaning: Record<"ar" | "en" | "fr" | "ru", string>;
}

const L = (upper: string, word: string, key: string, at: Pos, lesson: number,
  meaning: Letter["meaning"]): Letter =>
  ({ upper, lower: upper.toLowerCase(), word, key, at, lesson, meaning });

export const ALPHABET: Letter[] = [
  L("А", "апельси́н", "apelsin", "start", 1,
    { ar: "برتقالة", en: "orange", fr: "orange", ru: "апельсин" }),
  L("Б", "банк", "bank", "start", 3,
    { ar: "بنك", en: "bank", fr: "banque", ru: "банк" }),
  L("В", "вода́", "voda", "start", 3,
    { ar: "ماء", en: "water", fr: "eau", ru: "вода" }),
  L("Г", "го́род", "gorod", "start", 3,
    { ar: "مدينة", en: "city", fr: "ville", ru: "город" }),
  L("Д", "дом", "dom", "start", 3,
    { ar: "بيت", en: "house, home", fr: "maison", ru: "дом" }),
  L("Е", "еда́", "eda", "start", 4,
    { ar: "طعام", en: "food", fr: "nourriture", ru: "еда" }),
  L("Ё", "ёж", "yozh", "start", 4,
    { ar: "قنفذ", en: "hedgehog", fr: "hérisson", ru: "ёж" }),
  L("Ж", "журна́л", "zhurnal", "start", 5,
    { ar: "مجلة", en: "magazine", fr: "magazine", ru: "журнал" }),
  L("З", "зал", "zal", "start", 3,
    { ar: "قاعة", en: "hall", fr: "salle", ru: "зал" }),
  L("И", "игру́шка", "igrushka", "start", 2,
    { ar: "لعبة", en: "toy", fr: "jouet", ru: "игрушка" }),
  L("Й", "трамва́й", "tramvay", "end", 4,
    { ar: "ترام", en: "tram", fr: "tramway", ru: "трамвай" }),
  L("К", "кот", "kot", "start", 1,
    { ar: "قط", en: "cat", fr: "chat", ru: "кот" }),
  L("Л", "ла́мпа", "lampa", "start", 3,
    { ar: "مصباح", en: "lamp", fr: "lampe", ru: "лампа" }),
  L("М", "ма́ма", "mama", "start", 1,
    { ar: "ماما", en: "mum", fr: "maman", ru: "мама" }),
  L("Н", "нос", "nos", "start", 2,
    { ar: "أنف", en: "nose", fr: "nez", ru: "нос" }),
  L("О", "окно́", "okno", "start", 1,
    { ar: "نافذة", en: "window", fr: "fenêtre", ru: "окно" }),
  L("П", "па́па", "papa", "start", 2,
    { ar: "بابا", en: "dad", fr: "papa", ru: "папа" }),
  L("Р", "рис", "ris", "start", 2,
    { ar: "أرز", en: "rice", fr: "riz", ru: "рис" }),
  L("С", "стол", "stol", "start", 2,
    { ar: "طاولة", en: "table", fr: "table", ru: "стол" }),
  L("Т", "телефо́н", "telefon", "start", 1,
    { ar: "هاتف", en: "phone", fr: "téléphone", ru: "телефон" }),
  L("У", "у́тка", "utka", "start", 1,
    { ar: "بطة", en: "duck", fr: "canard", ru: "утка" }),
  L("Ф", "фо́то", "foto", "start", 6,
    { ar: "صورة فوتوغرافية", en: "photo", fr: "photo", ru: "фото" }),
  L("Х", "хлеб", "khleb", "start", 6,
    { ar: "خبز", en: "bread", fr: "pain", ru: "хлеб" }),
  L("Ц", "центр", "tsentr", "start", 5,
    { ar: "مركز المدينة", en: "city centre", fr: "centre-ville", ru: "центр" }),
  L("Ч", "чай", "chay", "start", 5,
    { ar: "شاي", en: "tea", fr: "thé", ru: "чай" }),
  L("Ш", "шко́ла", "shkola", "start", 5,
    { ar: "مدرسة", en: "school", fr: "école", ru: "школа" }),
  L("Щ", "борщ", "borshch", "end", 5,
    { ar: "بورش (حساء الشمندر)", en: "borsch", fr: "bortsch", ru: "борщ" }),
  L("Ъ", "подъе́зд", "podyezd", "middle", 6,
    { ar: "مدخل العمارة", en: "entrance of a building", fr: "entrée d’immeuble", ru: "подъезд" }),
  L("Ы", "сын", "syn", "middle", 2,
    { ar: "ابن", en: "son", fr: "fils", ru: "сын" }),
  L("Ь", "дверь", "dver", "end", 6,
    { ar: "باب", en: "door", fr: "porte", ru: "дверь" }),
  L("Э", "экра́н", "ekran", "start", 2,
    { ar: "شاشة", en: "screen", fr: "écran", ru: "экран" }),
  L("Ю", "ю́бка", "yubka", "start", 4,
    { ar: "تنورة", en: "skirt", fr: "jupe", ru: "юбка" }),
  L("Я", "я́блоко", "yabloko", "start", 4,
    { ar: "تفاحة", en: "apple", fr: "pomme", ru: "яблоко" }),
];
