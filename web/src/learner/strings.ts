import { addStrings, type Lang } from "../shared/i18n";

addStrings({
  ru: {
    login_title: "Вход", register_title: "Регистрация", email: "Электронная почта", password: "Пароль",
    full_name: "Имя и фамилия", sign_in: "Войти", sign_up: "Зарегистрироваться",
    no_account: "Нет аккаунта?", have_account: "Уже есть аккаунт?", i_am: "Я",
    as_student: "студент", as_teacher: "преподаватель", native_lang: "Родной язык",
    explain_lang: "Язык объяснений", password_hint: "Не меньше 8 символов", interface_lang: "Язык страницы",
    err_invalid_credentials: "Неверная почта или пароль.", err_email_taken: "Аккаунт с этой почтой уже есть.",
    err_teacher_signup_disabled: "Аккаунт преподавателя создаёт администратор.",
    err_validation: "Проверьте заполнение полей.", err_unknown: "Не удалось выполнить запрос.",
    teacher_home: "Мои группы", teacher_soon: "Создание групп и отчёты появятся на следующем этапе.",
    teacher_note: "Вы видите только своих студентов — тех, кто вступил в вашу группу по коду.",
  },
  ar: {
    login_title: "تسجيل الدخول", register_title: "إنشاء حساب", email: "البريد الإلكتروني", password: "كلمة المرور",
    full_name: "الاسم الكامل", sign_in: "دخول", sign_up: "إنشاء الحساب",
    no_account: "ليس لديك حساب؟", have_account: "لديك حساب؟", i_am: "أنا",
    as_student: "طالب", as_teacher: "معلّم", native_lang: "اللغة الأم",
    explain_lang: "لغة الشرح", password_hint: "8 أحرف على الأقل", interface_lang: "لغة الصفحة",
    err_invalid_credentials: "البريد أو كلمة المرور غير صحيحة.", err_email_taken: "يوجد حساب بهذا البريد.",
    err_teacher_signup_disabled: "حساب المعلّم ينشئه المدير.",
    err_validation: "تحقّق من الحقول.", err_unknown: "تعذّر تنفيذ الطلب.",
  },
  en: {
    login_title: "Sign in", register_title: "Create an account", email: "E-mail", password: "Password",
    full_name: "Full name", sign_in: "Sign in", sign_up: "Create account",
    no_account: "No account yet?", have_account: "Already have an account?", i_am: "I am a",
    as_student: "student", as_teacher: "teacher", native_lang: "Native language",
    explain_lang: "Explanations in", password_hint: "At least 8 characters", interface_lang: "Page language",
    err_invalid_credentials: "E-mail or password is incorrect.", err_email_taken: "An account with this e-mail exists.",
    err_teacher_signup_disabled: "Teacher accounts are created by an administrator.",
    err_validation: "Please check the fields.", err_unknown: "The request failed.",
  },
  fr: {
    login_title: "Connexion", register_title: "Créer un compte", email: "E-mail", password: "Mot de passe",
    full_name: "Nom complet", sign_in: "Se connecter", sign_up: "Créer le compte",
    no_account: "Pas encore de compte ?", have_account: "Déjà un compte ?", i_am: "Je suis",
    as_student: "étudiant", as_teacher: "enseignant", native_lang: "Langue maternelle",
    explain_lang: "Explications en", password_hint: "Au moins 8 caractères", interface_lang: "Langue de la page",
    err_invalid_credentials: "E-mail ou mot de passe incorrect.", err_email_taken: "Un compte existe déjà avec cet e-mail.",
    err_teacher_signup_disabled: "Les comptes enseignants sont créés par un administrateur.",
    err_validation: "Vérifiez les champs.", err_unknown: "La requête a échoué.",
  },
});

addStrings({
  "ru": {
    "teacher_home": "Мои группы",
    "teacher_note": "Вы видите только своих студентов — тех, кто вступил в вашу группу по коду.",
    "new_group": "Новая группа",
    "create": "Создать",
    "invite_students": "Пригласить студентов",
    "code_for_students": "Код для студентов",
    "code_shown_once": "код показывается один раз, в базе хранится только его хеш",
    "students": "Студенты",
    "students_short": "студ.",
    "active_week": "активны за 7 дней",
    "lessons_completed": "Пройдено уроков",
    "frequent_errors": "Самые частые ошибки группы",
    "errors_none_group": "Ошибок пока нет: студенты ещё не отвечали.",
    "answers_ru": "ответов",
    "few_data": "мало данных",
    "no_students": "В группе пока нет студентов. Дайте им код приглашения.",
    "student": "Студент",
    "avg_score": "Средний балл",
    "last_activity": "Последняя активность",
    "no_groups_teacher": "Создайте первую группу слева.",
    "err_group_exists": "Группа с таким названием уже есть.",
    "my_progress": "Мой прогресс"
  },
  "ar": {
    "my_progress": "تقدّمي",
    "lessons_done": "دروس مكتملة",
    "unit_test": "اختبار",
    "in_order": "أكمل الدروس بالترتيب، فيُفتح كل درس بعد الذي قبله.",
    "where_wrong": "أين تخطئ أكثر",
    "errors_window": "آخر {days} يومًا · الموضوعات التي أجبت فيها {n} مرات على الأقل",
    "errors_none": "لا أخطاء كافية لعرضها بعد. تابع الدروس.",
    "answers": "إجابة",
    "review_lesson": "راجع",
    "errors_early": "بيانات قليلة بعد",
    "my_groups": "مجموعاتي",
    "no_groups": "لست في أي مجموعة.",
    "invite_code": "كود الدعوة من معلّمك",
    "join": "انضمّ",
    "joined": "انضممت إلى",
    "already_member": "أنت عضو في",
    "err_invite_invalid": "الكود غير صحيح أو انتهت صلاحيته.",
    "privacy_note": "هذه البيانات لك وحدك. إذا انضممت إلى مجموعة يرى معلّمك ملخّصها في تقرير المجموعة.",
    "teacher_home": "مجموعاتي"
  },
  "en": {
    "my_progress": "My progress",
    "lessons_done": "lessons completed",
    "unit_test": "Test",
    "in_order": "Lessons open in order, each after the previous one.",
    "where_wrong": "Where you go wrong most",
    "errors_window": "Last {days} days · topics with at least {n} answers",
    "errors_none": "Not enough mistakes to show yet. Keep going.",
    "answers": "answers",
    "review_lesson": "Review",
    "errors_early": "Little data so far",
    "my_groups": "My groups",
    "no_groups": "You are not in a group.",
    "invite_code": "Invite code from your teacher",
    "join": "Join",
    "joined": "You joined",
    "already_member": "You are already in",
    "err_invite_invalid": "The code is wrong or expired.",
    "privacy_note": "This is yours alone. If you join a group, your teacher sees a summary in the group report.",
    "teacher_home": "My groups"
  },
  "fr": {
    "my_progress": "Ma progression",
    "lessons_done": "leçons terminées",
    "unit_test": "Test",
    "in_order": "Les leçons s’ouvrent dans l’ordre, chacune après la précédente.",
    "where_wrong": "Où vous vous trompez le plus",
    "errors_window": "{days} derniers jours · sujets avec au moins {n} réponses",
    "errors_none": "Pas encore assez d’erreurs à montrer. Continuez.",
    "answers": "réponses",
    "review_lesson": "Revoir",
    "errors_early": "Peu de données",
    "my_groups": "Mes groupes",
    "no_groups": "Vous n’êtes dans aucun groupe.",
    "invite_code": "Code d’invitation de l’enseignant",
    "join": "Rejoindre",
    "joined": "Vous avez rejoint",
    "already_member": "Vous êtes déjà dans",
    "err_invite_invalid": "Le code est faux ou expiré.",
    "privacy_note": "Ces données sont à vous seul. Dans un groupe, l’enseignant en voit un résumé.",
    "teacher_home": "Mes groupes"
  }
});

addStrings({
  ru: { native_search: "Найдите свой язык", native_survey: "Языки студентов университета", native_all: "Все языки", native_none: "Язык не найден", by_language: "Языки студентов" },
  ar: { native_search: "ابحث عن لغتك", native_survey: "لغات طلاب الجامعة", native_all: "كل اللغات", native_none: "لم نجد هذه اللغة", by_language: "Students by language" },
  en: { native_search: "Find your language", native_survey: "Languages of our students", native_all: "All languages", native_none: "No language found", by_language: "Students by language" },
  fr: { native_search: "Cherchez votre langue", native_survey: "Langues de nos étudiants", native_all: "Toutes les langues", native_none: "Aucune langue trouvée", by_language: "Students by language" },
});

addStrings({
  ru: {
    remove: "Исключить", confirm_remove: "Исключить {name} из группы? Результаты студента сохранятся у него, но вы перестанете их видеть.",
    archive_group: "Архивировать группу", archive_note: "группа исчезнет из списка, коды перестанут действовать, записи сохранятся",
    confirm_archive: "Архивировать группу {name}? Студенты выйдут из неё, коды приглашения перестанут действовать.",
  },
  ar: {
    leave_group: "مغادرة", confirm_leave: "مغادرة المجموعة {name}؟ سيبقى تقدّمك لك، لكن المعلّم لن يراه. للعودة تحتاج كودًا جديدًا.",
  },
  en: {
    leave_group: "Leave", confirm_leave: "Leave {name}? Your progress stays yours, but the teacher will no longer see it. To come back you need a new code.",
  },
  fr: {
    leave_group: "Quitter", confirm_leave: "Quitter {name} ? Votre progression reste la vôtre, mais l’enseignant ne la verra plus. Pour revenir, il faut un nouveau code.",
  },
});

// Russian chooses the noun form by the number's last digits: 1 слово,
// 3 слова, 5 слов, 11 слов, 21 слово. forms = [one, few, many].
export function ruPlural(n: number, forms: [string, string, string]): string {
  const d = n % 10, h = n % 100;
  return forms[d === 1 && h !== 11 ? 0 : d >= 2 && d <= 4 && (h < 12 || h > 14) ? 1 : 2];
}

export const wordsLabel = (n: number) => `${n} ${ruPlural(n, ["слово", "слова", "слов"])}`;

// "из 1 студента", "из 2 студентов": after из the noun is genitive, so only
// the singular/plural split matters. The French noun follows the first number.
export function studentsNoun(n: number, total: number, lang: string): string {
  if (lang === "fr") return n > 1 ? "étudiants" : "étudiant";
  if (lang === "en") return total === 1 ? "student" : "students";
  if (lang === "ar") return "";
  return total % 10 === 1 && total % 100 !== 11 ? "студента" : "студентов";
}

// "8 إجابة" is wrong Arabic and "1 answers" wrong English: the counted word
// changes with the number, and differently in each language.
export function answersLabel(n: number, lang: Lang | "ru"): string {
  if (lang === "ar") {
    if (n === 1) return "إجابة واحدة";
    if (n === 2) return "إجابتان";
    if (n >= 3 && n <= 10) return `${n} إجابات`;
    return `${n} إجابة`;
  }
  if (lang === "ru") {
    const d = n % 10, h = n % 100;
    return `${n} ${d === 1 && h !== 11 ? "ответ" : d >= 2 && d <= 4 && (h < 12 || h > 14) ? "ответа" : "ответов"}`;
  }
  if (lang === "fr") return `${n} ${n > 1 ? "réponses" : "réponse"}`;
  return `${n} ${n === 1 ? "answer" : "answers"}`;
}

// Homework and review.
addStrings({
  ar: {
    homework: "واجباتي", review: "المراجعة", no_homework: "لا واجبات الآن.",
    hw_lesson: "درس", hw_quiz: "اختبار", hw_list: "كلمات للمراجعة",
    st_assigned: "لم يبدأ", st_started: "بدأته", st_completed: "تمّ", due: "التسليم", overdue: "متأخر",
    open_lesson: "افتح الدرس", take_quiz: "ابدأ الاختبار", review_words: "راجع الكلمات", from_group: "من",
    question_n: "السؤال {n} من {total}", next: "التالي", hand_in: "سلّم الاختبار",
    confirm_hand_in: "تسليم الاختبار؟ الأسئلة التي لم تُجب عنها تُحسب خطأ.",
    quiz_note: "لا تظهر النتيجة إلا بعد التسليم.", your_score: "نتيجتك", back_homework: "إلى واجباتي",
    quiz_done_already: "سلّمت هذا الاختبار من قبل.",
    review_today: "للمراجعة الآن", review_none: "لا كلمات للمراجعة الآن.", review_next: "الموعد التالي",
    show_meaning: "أظهر المعنى", g_again: "لم أتذكر", g_hard: "صعب", g_good: "تذكّرت", g_easy: "سهل جدًا",
    review_note: "الكلمة التي تتذكّرها تعود بعد أيام، والتي تنساها تعود بعد دقائق.",
    review_done: "انتهت مراجعة اليوم.", words_total: "كل كلماتك",
  },
  en: {
    homework: "Homework", review: "Review", no_homework: "No homework right now.",
    hw_lesson: "Lesson", hw_quiz: "Test", hw_list: "Words to review",
    st_assigned: "Not started", st_started: "Started", st_completed: "Done", due: "Due", overdue: "Overdue",
    open_lesson: "Open the lesson", take_quiz: "Start the test", review_words: "Review the words", from_group: "from",
    question_n: "Question {n} of {total}", next: "Next", hand_in: "Hand in",
    confirm_hand_in: "Hand in the test? Unanswered questions count as wrong.",
    quiz_note: "You see the result only after handing in.", your_score: "Your score", back_homework: "Back to homework",
    quiz_done_already: "You have already handed this test in.",
    review_today: "To review now", review_none: "Nothing to review right now.", review_next: "Next review",
    show_meaning: "Show the meaning", g_again: "Forgot", g_hard: "Hard", g_good: "Remembered", g_easy: "Easy",
    review_note: "A word you remember comes back in days, a forgotten one in minutes.",
    review_done: "Today's review is done.", words_total: "All your words",
  },
  fr: {
    homework: "Mes devoirs", review: "Révision", no_homework: "Aucun devoir pour l’instant.",
    hw_lesson: "Leçon", hw_quiz: "Test", hw_list: "Mots à réviser",
    st_assigned: "Pas commencé", st_started: "Commencé", st_completed: "Fait", due: "À rendre", overdue: "En retard",
    open_lesson: "Ouvrir la leçon", take_quiz: "Commencer le test", review_words: "Réviser les mots", from_group: "de",
    question_n: "Question {n} sur {total}", next: "Suivant", hand_in: "Rendre le test",
    confirm_hand_in: "Rendre le test ? Les questions sans réponse comptent comme fausses.",
    quiz_note: "Le résultat s’affiche seulement après avoir rendu le test.", your_score: "Votre note", back_homework: "Retour aux devoirs",
    quiz_done_already: "Vous avez déjà rendu ce test.",
    review_today: "À réviser maintenant", review_none: "Rien à réviser pour l’instant.", review_next: "Prochaine révision",
    show_meaning: "Voir le sens", g_again: "Oublié", g_hard: "Difficile", g_good: "Retenu", g_easy: "Facile",
    review_note: "Un mot retenu revient dans quelques jours, un mot oublié dans quelques minutes.",
    review_done: "La révision du jour est terminée.", words_total: "Tous vos mots",
  },
  ru: {
    assignments: "Задания", new_assignment: "Новое задание", hw_type: "Что задать",
    hw_lesson: "Урок", hw_quiz: "Тест", hw_list: "Слова для повторения",
    hw_from: "Источник", hw_grammar: "Тема грамматики", hw_lesson_pick: "Урок", questions_n: "Вопросов",
    due_days: "Срок, дней", hw_title: "Название (необязательно)", assign: "Задать",
    no_assignments: "Заданий пока нет.", done_of: "выполнили", due: "Срок", status: "Статус", score: "Балл",
    st_assigned: "не начал", st_started: "начал", st_completed: "выполнил",
    hw_questions: "вопр.", hw_words: "слов", from_grammar: "по теме грамматики", from_lesson: "по уроку",
    err_bank_empty: "По этой теме пока нет вопросов.", err_no_students: "В группе нет студентов.",
    hw_created: "Задание отправлено студентам группы.",
    few_questions: "В банке по этому выбору только {n} вопр. — в тесте будет {n}.",
    attempts_n: "Попыток", best_score: "Лучший балл", words_reviewed: "Повторено слов",
    delete_hw: "Удалить задание", delete_hw_note: "оно исчезнет у студентов, их ответы и результаты сохранятся",
    confirm_delete_hw: "Удалить задание «{name}»? Студенты перестанут его видеть, их ответы сохранятся.",
  },
});

// The unit test (ФТ-12).
addStrings({
  ar: {
    unit_test_about: "{q} أسئلة من دروس الوحدة كلها. النجاح من {n}%، وبه تُفتح الوحدة التالية.",
    unit_tries: "محاولاتك: {a}", best: "أفضل نتيجة", unit_passed_short: "ناجح",
    unit_passed: "نجحت! فُتحت الوحدة التالية.", unit_failed: "لم تصل إلى {n}%. راجع الأخطاء ثم أعد الاختبار؛ ستأتيك أسئلة أخرى.",
    retake: "أعد الاختبار", unit_locked: "أكمل دروس الوحدة كلها أولًا.", unit_no_test: "لا اختبار لهذه الوحدة بعد.",
    back_course: "إلى مساري", unit_test_title: "اختبار الوحدة",
  },
  en: {
    unit_test_about: "{q} questions from every lesson of the unit. {n}% to pass; passing opens the next unit.",
    unit_tries: "Your tries: {a}", best: "Best", unit_passed_short: "passed",
    unit_passed: "Passed! The next unit is open.", unit_failed: "Below {n}%. Look at the mistakes and try again; you will get other questions.",
    retake: "Take it again", unit_locked: "Finish every lesson of the unit first.", unit_no_test: "This unit has no test yet.",
    back_course: "Back to my course", unit_test_title: "Unit test",
  },
  fr: {
    unit_test_about: "{q} questions sur toutes les leçons de l’unité. Il faut {n} % pour réussir ; cela ouvre l’unité suivante.",
    unit_tries: "Vos essais : {a}", best: "Meilleur", unit_passed_short: "réussi",
    unit_passed: "Réussi ! L’unité suivante est ouverte.", unit_failed: "Moins de {n} %. Revoyez les erreurs et recommencez ; vous aurez d’autres questions.",
    retake: "Recommencer", unit_locked: "Terminez d’abord toutes les leçons de l’unité.", unit_no_test: "Pas encore de test pour cette unité.",
    back_course: "Retour au parcours", unit_test_title: "Test de l’unité",
  },
});

// Account settings (the student's own languages).
addStrings({
  ru: { my_account: "Мой аккаунт", account_title: "Мой аккаунт", account_languages: "Языки", account_languages_note: "Сохраняется в аккаунте и действует на всех устройствах.", account_save: "Сохранить", account_saved: "Сохранено." },
  ar: { my_account: "حسابي", account_title: "حسابي", account_languages: "اللغات", account_languages_note: "يُحفظ في حسابك ويعمل على كل أجهزتك. أما قائمة اللغة أعلى الصفحة فتغيّر هذا الجهاز فقط.", account_save: "احفظ", account_saved: "حُفظت التغييرات." },
  en: { my_account: "My account", account_title: "My account", account_languages: "Languages", account_languages_note: "Saved in your account, on every device. The language menu at the top changes this device only.", account_save: "Save", account_saved: "Saved." },
  fr: { my_account: "Mon compte", account_title: "Mon compte", account_languages: "Langues", account_languages_note: "Enregistré dans votre compte, sur tous vos appareils. Le menu de langue en haut ne change que cet appareil.", account_save: "Enregistrer", account_saved: "Enregistré." },
});

// The teacher acts on what the report shows: who made an error, and homework
// for some of the group only.
addStrings({
  ru: {
    err_students: "Ошиблись: {n} из {total} {who}", err_whole_group: "вся группа",
    hw_to: "Кому", hw_whole_group: "Всей группе", hw_some_students: "Выбранным студентам",
    err_pick_student: "Отметьте хотя бы одного студента.",
  },
  ar: {
    err_students: "أخطأ فيه: {n} من {total}", err_whole_group: "المجموعة كلها",
    hw_to: "لمن", hw_whole_group: "للمجموعة كلها", hw_some_students: "لطلاب أختارهم",
    err_pick_student: "اختر طالبًا واحدًا على الأقل.",
  },
  en: {
    err_students: "Wrong: {n} of {total} {who}", err_whole_group: "the whole group",
    hw_to: "For", hw_whole_group: "The whole group", hw_some_students: "Chosen students",
    err_pick_student: "Tick at least one student.",
  },
  fr: {
    err_students: "Erreurs : {n} {who} sur {total}", err_whole_group: "tout le groupe",
    hw_to: "Pour", hw_whole_group: "Tout le groupe", hw_some_students: "Étudiants choisis",
    err_pick_student: "Cochez au moins un étudiant.",
  },
});

// Word-list results: the words a student forgot the last time they saw them.
addStrings({
  ru: { words_forgotten: "Не вспомнил(а)", none_forgotten: "—" },
  ar: { words_forgotten: "لم يتذكّرها", none_forgotten: "—" },
  en: { words_forgotten: "Not recalled", none_forgotten: "—" },
  fr: { words_forgotten: "Pas retenus", none_forgotten: "—" },
});

addStrings({
  ru: { password_repeat: "Повторите пароль", password_mismatch: "Пароли не совпадают", show_password: "Показать пароль", hide_password: "Скрыть пароль" },
  ar: { password_repeat: "أعد كتابة كلمة المرور", password_mismatch: "كلمتا المرور غير متطابقتين", show_password: "إظهار كلمة المرور", hide_password: "إخفاء كلمة المرور" },
  en: { password_repeat: "Repeat password", password_mismatch: "The passwords do not match", show_password: "Show password", hide_password: "Hide password" },
  fr: { password_repeat: "Répétez le mot de passe", password_mismatch: "Les mots de passe ne correspondent pas", show_password: "Afficher le mot de passe", hide_password: "Masquer le mot de passe" },
});

addStrings({
  ru: {
    check_email_title: "Подтвердите e-mail", check_email_sent: "Мы отправили ссылку для подтверждения на адрес",
    check_email_hint: "Откройте письмо и перейдите по ссылке, затем нажмите «Я подтвердил(а), продолжить». Если письма нет, проверьте папку «Спам».",
    confirmed_continue: "Я подтвердил(а), продолжить", resend_email: "Отправить письмо ещё раз", resend_done: "Письмо отправлено ещё раз.",
    still_not_verified: "E-mail ещё не подтверждён. Откройте ссылку из письма и попробуйте снова.",
    verifying: "Подтверждаем e-mail…", link_problem_hint: "Войдите, чтобы получить новое письмо:",
    err_email_not_verified: "Сначала подтвердите e-mail по ссылке из письма.",
    err_link_expired: "Срок действия ссылки истёк.", err_link_invalid: "Ссылка недействительна.",
  },
  ar: {
    check_email_title: "تأكيد البريد الإلكتروني", check_email_sent: "أرسلنا رابط التأكيد إلى",
    check_email_hint: "افتح الرسالة واضغط الرابط، ثم اضغط «أكدت بريدي، متابعة». إن لم تجد الرسالة فانظر في مجلد الرسائل غير المرغوب فيها (Spam).",
    confirmed_continue: "أكدت بريدي، متابعة", resend_email: "إعادة إرسال رسالة التأكيد", resend_done: "أرسلنا الرسالة مرة أخرى.",
    still_not_verified: "لم يُؤكَّد البريد بعد. افتح رابط التأكيد ثم حاول مجددًا.",
    verifying: "جارٍ تأكيد البريد…", link_problem_hint: "سجّل الدخول لتصلك رسالة جديدة:",
    err_email_not_verified: "أكّد بريدك أولًا من الرابط الذي أرسلناه.",
    err_link_expired: "انتهت صلاحية الرابط.", err_link_invalid: "الرابط غير صالح.",
  },
  en: {
    check_email_title: "Confirm your e-mail", check_email_sent: "We sent a confirmation link to",
    check_email_hint: "Open the letter and follow the link, then press «I have confirmed, continue». No letter? Look in the Spam folder.",
    confirmed_continue: "I have confirmed, continue", resend_email: "Send the letter again", resend_done: "The letter was sent again.",
    still_not_verified: "The e-mail is not confirmed yet. Open the link in the letter and try again.",
    verifying: "Confirming your e-mail…", link_problem_hint: "Sign in to get a new letter:",
    err_email_not_verified: "Confirm your e-mail first, with the link we sent.",
    err_link_expired: "The link has expired.", err_link_invalid: "The link is not valid.",
  },
  fr: {
    check_email_title: "Confirmez votre e-mail", check_email_sent: "Nous avons envoyé un lien de confirmation à",
    check_email_hint: "Ouvrez la lettre et suivez le lien, puis appuyez sur « J’ai confirmé, continuer ». Pas de lettre ? Regardez dans les spams.",
    confirmed_continue: "J’ai confirmé, continuer", resend_email: "Renvoyer la lettre", resend_done: "La lettre a été renvoyée.",
    still_not_verified: "L’e-mail n’est pas encore confirmé. Ouvrez le lien de la lettre et réessayez.",
    verifying: "Confirmation de l’e-mail…", link_problem_hint: "Connectez-vous pour recevoir une nouvelle lettre :",
    err_email_not_verified: "Confirmez d’abord votre e-mail avec le lien envoyé.",
    err_link_expired: "Le lien a expiré.", err_link_invalid: "Le lien n’est pas valide.",
  },
});
