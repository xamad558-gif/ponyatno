// Interface strings. Students see their explanation language (ar/en/fr);
// teachers and editors work in Russian (МП-1). Direction belongs to the
// script, so Arabic turns the page right-to-left (МП-3).

export type Lang = "ar" | "en" | "fr" | "ru";

export const dirOf = (lang: Lang) => (lang === "ar" ? "rtl" : "ltr");

type Dict = Record<string, string>;

const shared: Record<Lang, Dict> = {
  ru: {
    language: "Язык", language_note: "Язык объяснений на этом устройстве. Сохранить для аккаунта можно в настройках.",
    app: "Понятно", logout: "Выйти", loading: "Загрузка…", error: "Что-то пошло не так",
    my_course: "Мой курс", lessons: "уроков", start: "Начать", soon: "Скоро",
    role_student: "студент", role_teacher: "преподаватель", role_editor: "редактор", role_admin: "администратор",
    login_missing: "Вход ещё не подключён в этой сборке.",
  },
  ar: {
    language: "اللغة", language_note: "لغة الشرح على هذا الجهاز. لحفظها في حسابك افتح إعدادات الحساب.",
    app: "Понятно", logout: "خروج", loading: "جارٍ التحميل…", error: "حدث خطأ ما",
    my_course: "مساري", lessons: "دروس", start: "ابدأ", soon: "قريبًا",
    role_student: "طالب", role_teacher: "معلّم", role_editor: "محرّر", role_admin: "مدير",
    login_missing: "تسجيل الدخول غير متصل في هذه النسخة.",
  },
  en: {
    language: "Language", language_note: "Explanation language on this device. To keep it in your account, open the account settings.",
    app: "Понятно", logout: "Log out", loading: "Loading…", error: "Something went wrong",
    my_course: "My course", lessons: "lessons", start: "Start", soon: "Soon",
    role_student: "student", role_teacher: "teacher", role_editor: "editor", role_admin: "administrator",
    login_missing: "Sign-in is not connected in this build.",
  },
  fr: {
    language: "Langue", language_note: "Langue des explications sur cet appareil. Pour l’enregistrer dans votre compte, ouvrez les paramètres du compte.",
    app: "Понятно", logout: "Se déconnecter", loading: "Chargement…", error: "Une erreur est survenue",
    my_course: "Mon parcours", lessons: "leçons", start: "Commencer", soon: "Bientôt",
    role_student: "étudiant", role_teacher: "enseignant", role_editor: "éditeur", role_admin: "administrateur",
    login_missing: "La connexion n’est pas branchée dans cette version.",
  },
};

// Other modules add their own strings without editing this file.
const extra: Record<Lang, Dict> = { ru: {}, ar: {}, en: {}, fr: {} };

export function addStrings(strings: Partial<Record<Lang, Dict>>) {
  for (const lang of Object.keys(strings) as Lang[]) Object.assign(extra[lang], strings[lang]);
}

export function translator(lang: Lang) {
  return (key: string) => extra[lang][key] ?? shared[lang][key] ?? extra.en[key] ?? shared.en[key] ?? key;
}
