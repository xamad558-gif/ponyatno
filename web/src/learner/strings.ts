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
