import { addStrings } from "../shared/i18n";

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
  ru: { native_search: "Найдите свой язык", native_survey: "Языки студентов университета", native_all: "Все языки", native_none: "Язык не найден", by_language: "Языки студентов" },
  ar: { native_search: "ابحث عن لغتك", native_survey: "لغات طلاب الجامعة", native_all: "كل اللغات", native_none: "لم نجد هذه اللغة", by_language: "Students by language" },
  en: { native_search: "Find your language", native_survey: "Languages of our students", native_all: "All languages", native_none: "No language found", by_language: "Students by language" },
  fr: { native_search: "Cherchez votre langue", native_survey: "Langues de nos étudiants", native_all: "Toutes les langues", native_none: "Aucune langue trouvée", by_language: "Students by language" },
});
