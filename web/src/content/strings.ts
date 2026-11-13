import { addStrings, type Lang } from "../shared/i18n";

addStrings({
  ar: {
    unit_station: "اختبار الوحدة", unit_station_note: "النجاح منه يفتح الوحدة التالية", locked: "مقفل", next: "التالي", back: "السابق", check: "تحقّق", show_translation: "اعرض الترجمة", listen: "استمع", listen_tts: "صوت المتصفح، إلى أن تُضاف التسجيلات", correct: "صحيح!",
    wrong: "ليس صحيحًا", expected: "الإجابة الصحيحة", finish: "أنهِ الدرس", done_title: "أحسنت!",
    done_score: "إجابات صحيحة", to_map: "العودة إلى الخريطة", open: "افتح", lesson_word: "كلمة",
    lesson_sentence: "جملة", lesson_rule: "قاعدة", lesson_dialogue: "حوار", lesson_exercise: "تمرين",
    offline_check: "التحقق محليًا: لم تُحفظ الإجابة.", type_here: "اكتب هنا",
  },
  en: {
    unit_station: "Unit test", unit_station_note: "Passing it opens the next unit", locked: "Locked", next: "Next", back: "Back", check: "Check", show_translation: "Show translation", listen: "Listen", listen_tts: "Browser voice until recordings are added", correct: "Correct!",
    wrong: "Not quite", expected: "Expected answer", finish: "Finish the lesson", done_title: "Well done!",
    done_score: "correct answers", to_map: "Back to the map", open: "Open", lesson_word: "Word",
    lesson_sentence: "Sentence", lesson_rule: "Rule", lesson_dialogue: "Dialogue", lesson_exercise: "Exercise",
    offline_check: "Checked locally: the answer was not saved.", type_here: "Type here",
  },
  fr: {
    unit_station: "Test de l’unité", unit_station_note: "Le réussir ouvre l’unité suivante", locked: "Verrouillé", next: "Suivant", back: "Précédent", check: "Vérifier", show_translation: "Voir la traduction", listen: "Écouter", listen_tts: "Voix du navigateur, en attendant les enregistrements", correct: "Correct !",
    wrong: "Pas tout à fait", expected: "Réponse attendue", finish: "Terminer la leçon", done_title: "Bravo !",
    done_score: "réponses correctes", to_map: "Retour à la carte", open: "Ouvrir", lesson_word: "Mot",
    lesson_sentence: "Phrase", lesson_rule: "Règle", lesson_dialogue: "Dialogue", lesson_exercise: "Exercice",
    offline_check: "Vérifié localement : la réponse n’a pas été enregistrée.", type_here: "Écrivez ici",
  },
  ru: {
    unit_station: "Итоговый тест", unit_station_note: "Открывает следующую тему", locked: "Закрыто", next: "Далее", back: "Назад", check: "Проверить", show_translation: "Показать перевод", listen: "Слушать", listen_tts: "Голос браузера, пока нет записей", correct: "Верно!",
    wrong: "Неверно", expected: "Правильный ответ", finish: "Завершить урок", done_title: "Отлично!",
    done_score: "верных ответов", to_map: "К карте", open: "Открыть", lesson_word: "Слово",
    lesson_sentence: "Фраза", lesson_rule: "Правило", lesson_dialogue: "Диалог", lesson_exercise: "Упражнение",
    offline_check: "Проверено локально: ответ не сохранён.", type_here: "Введите",
  },
});

// "1 دروس" is wrong Arabic; counting words differ by language.
export function lessonsLabel(n: number, lang: Lang): string {
  if (lang === "ar") {
    if (n === 1) return "درس واحد";
    if (n === 2) return "درسان";
    if (n >= 3 && n <= 10) return `${n} دروس`;
    return `${n} درسًا`;
  }
  if (lang === "ru") {
    const d = n % 10, h = n % 100;
    const word = d === 1 && h !== 11 ? "урок" : d >= 2 && d <= 4 && (h < 12 || h > 14) ? "урока" : "уроков";
    return `${n} ${word}`;
  }
  if (lang === "fr") return `${n} ${n > 1 ? "leçons" : "leçon"}`;
  return `${n} ${n === 1 ? "lesson" : "lessons"}`;
}
