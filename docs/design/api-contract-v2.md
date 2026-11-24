# API Contract v2 — `GET /content/lessons/{lesson_id}`

`GET /api/v2/content/lessons/{lesson_id}`

هذه الوثيقة تذكر الفروق عن `api-contract-v1.md` فقط. كل ما لم يُذكر هنا يبقى كما هو في v1: المعاملات، ETag، سياسة اللغة §4، الأخطاء §5. سبب وجود v2 في `docs/adr/0003-lesson-contract-v1-and-v2.md`.

## الفرق بين الإصدارين

| | v1 | v2 |
|---|---|---|
| العنصر `scene` (§3.7) | لا يُعاد | يُعاد |
| التمرين `locate` (§3.6) | لا يُعاد | يُعاد |
| `position` | القيمة المخزنة، وقد تظهر فجوات | القيمة المخزنة |
| `missing_explanations` بلا `item_id` | لا تُعاد | تُعاد، مثل `cover_image.alt_explain` |

## توضيحات حُسمت عند التنفيذ

- **الدرس غير المنشور:** يرد هذا الـendpoint بـ404 لكل المستخدمين، بمن فيهم المحرر. المعاينة في `/content/editor/lessons/{id}`.
- **`lang.explain_used`:** لغة `title_explain`. يكون `null` إذا لم يُعرض عنوان الشرح. الارتداد لكل حقل يبقى في `missing_explanations`.
- **`field` في `missing_explanations`:** الأسماء المستخدمة: `title_explain`، `objective_explain`، `level.title_explain`، `topic.title_explain`، `cover_image.alt_explain`، `explanations`، `explain`، `examples.explain`، `image.alt_explain`، `explanation_explain`، `prompt_explain`، `hint_explain`، `lines[N].explain`، `lines[N].image.alt_explain`، `spots[N].explain`، `option.{id}`.
- **`ExerciseOption.text_explain` (إضافة 10.11.2026):** الخيار إما نص روسي في `text_target`، وإما نص بلغة الطالب في `text_explain`، مثل معنى الكلمة أو مقارنة صوت بحرف من لغته. يُخزَّن في `payload.options[].text_explain` بصيغة `{ar, en, fr}`، ويُختار بسياسة اللغة §4. الحقل اختياري ويُضاف إلى v1 وv2 معًا، فلا يكسر مستهلكًا قديمًا يقرأ `text_target` وحده.
- **`sentence.grammar_code`:** يُقرأ من `lesson_item.options.grammar_code`، لأن جدول `sentence` لا يحوي هذا الحقل.
- **`validation`:** يُرسل في وضع `client` فقط. `correct = {"id": X}` يصبح `{"correct_option_id": X}`، و`correct = {"spot": N}` يصبح `{"correct_spot": N}`، وغيرهما يُرسل كما هو.
- **`asset_id`:** الصور `img_{id}`. الصوت `aud_` مع بصمة للمفتاح، لأن الصوت بلا صف خاص به.
- **عدد الاستعلامات:** 13 لتجميع درس يضم كل الأنواع، ويضاف إليها استعلام المستخدم، بدل تقدير «نحو 8» في §7. العدد لا يكبر مع حجم الدرس، والاختبار يثبت ذلك.

- **شرح الخطأ `feedback_explain` و`blank_feedback_explain` (إضافة 24.11.2026، v2 فقط، Д-35):** لكل خيار في `options` حقل `feedback_explain`: لماذا هذا الخيار خاطئ، بلغة الطالب. ولتمرين الكتابة `fill_blank` حقل `blank_feedback_explain`: قاموس مفتاحه رقم الفراغ كما في `validation.blanks`، وقيمته شرح الخطأ فيه. يُخزَّنان في `payload.options[].feedback` و`payload.feedback` بصيغة `{ar, en, fr, error_code}`، ويُختاران بسياسة اللغة §4، ولا يُرسل `error_code`. يُرسلان **في وضع `client` فقط**، أي حيث يُرسل مفتاح الإجابة `validation` أصلًا، فلا يكشفان شيئًا جديدًا. في v1 يكون `feedback_explain` دائمًا `null` و`blank_feedback_explain` قاموسًا فارغًا. الغرض: يرى الطالب الشرح حين تُفحص إجابته في المتصفح (دون اتصال)، ويرى مدقق اللغة نصوص الشرح وهو يتصفح الدروس.

## بنك الأسئلة (إضافة 11.11.2026)

- **`GET /api/v1/content/bank`:** للمعلّم فقط. للطالب 403، وبلا رمز دخول 401. يعيد الدروس المنشورة، ولكل درس عدد أسئلة الاختبار وعدد الكلمات. ويعيد موضوعات القواعد التي لها أسئلة، مع عددها. منه يختار المعلّم ما يعطيه واجبًا.
- **الخدمة:** نظام المتعلّم يأخذ الأسئلة من `server/content/services/question_bank.py` ولا يقرأ جداول المحتوى مباشرة. الدالة `pick` تختار الأسئلة نفسها للبذرة (`seed`) نفسها. وتعيد كل سؤال نسخة مجمّدة فيها ثلاثة أجزاء: ما يراه الطالب، وما يحتاجه التصحيح، والإجابة الصحيحة. تُحفظ النسخة في `quiz_question`.
- **التصحيح:** `grade_frozen` تصحّح على النسخة المجمّدة، لا على التمرين الحالي. فتعديل التمرين بعد إعطاء الاختبار لا يغيّر نتيجته.
- **الأنواع:** يدخل الاختبار الآن `mcq` و`fill_blank` فقط. أما `listen` و`locate` فتنتظران الصوت والصور.

## مسائل مفتوحة في العقد

- **`grammar.examples`:** يعود قائمة فارغة، لأن المخطط لا يربط القاعدة بجمل.
- **`429 rate_limited`:** غير منفَّذ بعد.
