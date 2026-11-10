# API Contract v1 — `GET /content/lessons/{lesson_id}`

العقد الملزم بين نظام المحتوى (Хамад) ونظام المتعلّم (Ахмед).

> **منذ 07.11:** النوعان `scene` و`locate` يُعادان في `/api/v2/` فقط. انظر `api-contract-v2.md`.

> **قاعدة الالتزام:** بعد اعتماد هذه الوثيقة، لا يكتب أحمد شكل JSON من عنده، ولا يغيّر Хамад الاستجابة من طرفه. أي تغيير = تغيير عقد موثَّق في §10، وتغيير كاسر = `/api/v2/`.

---

## 1. المسار والمعاملات

```http
GET /api/v1/content/lessons/{lesson_id}
Authorization: Bearer <jwt>
If-None-Match: "l12-r3-ru-ar"        (اختياري)
```

| المعامل | النوع | افتراضي | ملاحظة |
|---|---|---|---|
| `lesson_id` | int (path) | — | |
| `explain_lang` | lang_code | `user_account.explain_lang` | لغة الشرح |
| `target_lang` | lang_code | `user_account.target_lang` | ثابت `ru` في V1، ويُقرأ لا يُكتب في الكود |
| `fallback_lang` | lang_code \| `none` | `user_account.fallback_lang` (افتراضيًا `en`) | §4 |

**الاستجابة الناجحة:** `200` مع الجسم أدناه، أو `304` بلا جسم.

```http
ETag: "l12-r3-ru-ar"
Cache-Control: private, max-age=0, must-revalidate
```

الوسم = `l{lesson_id}-r{revision}-{target}-{explain}`. اللغتان جزء منه لأنهما تمثيلان مختلفان للمورد نفسه.

**ETag يوفّر إعادة التحقق فقط.** العمل دون اتصال مسؤولية Service Worker + Cache API في العميل، وليس من هذا العقد.

---

## 2. الاستجابة العامة

```json
{
  "lesson_id": 12,
  "revision": 3,
  "published_at": "2026-10-15T12:00:00Z",

  "level":  { "code": "a1", "title_target": "A1", "title_explain": "المستوى A1" },
  "topic":  { "id": 4, "slug": "university",
              "title_target": "Университет", "title_explain": "الجامعة" },

  "title_target":       "В университете",
  "title_explain":      "في الجامعة",
  "objective_explain":  "الكلمات والعبارات الأساسية للدراسة في الجامعة",
  "cover_image": { "asset_id": "img_12", "url": "https://…", "width": 1600, "height": 900,
                   "alt_explain": "طلاب في قاعة محاضرات" },

  "lang": {
    "target": "ru",
    "explain_requested": "ar",
    "explain_used": "ar",
    "fallback_lang": "en",
    "missing_explanations": []
  },

  "items": [ /* §3 */ ]
}
```

### قاعدة اللغة في أسماء الحقول
كل حقل نصّي يحمل لاحقة لغته: `_target` للغة المتعلَّمة، `_explain` للغة الشرح. لا يوجد حقل نصّي بلا لاحقة. حقل `_explain` قد يكون `null` (انظر §4).

### كائن الوسائط
```json
{ "asset_id": "aud_881", "url": "https://cdn.../aud_881.mp3", "duration_ms": 1240 }
```
الصورة (منذ 003، القرار Д-43) كائن وسائط بحقول إضافية، كلها اختيارية فلا يتأثر عميل قديم:
```json
{ "asset_id": "img_55", "url": "https://…", "width": 1600, "height": 900,
  "alt_explain": "قاعة محاضرات فيها سبّورة" }
```
`alt_explain` هو الوصف البديل لقارئ الشاشة بلغة الشرح، ويتبع سياسة §4 (ارتداد معلَن إلى `fallback_lang`). `width` و`height` قد يغيبان في SVG.

مفتاح التخزين (`audio_key`، و`media_asset.storage_key`) **لا يظهر في الـAPI إطلاقًا**. مفتاح التخزين ملك الخادم، والرابط ملك العقد. الرابط قد يكون presigned وقصير العمر؛ `asset_id` ثابت ويصلح مفتاحًا للكاش في العميل.

---

## 3. أنواع العناصر — Discriminated Union

كل عنصر يحمل `type` كمميّز، و`item_id` (= `lesson_item.id`) و`position`. **العميل ملزم بتجاهل أي `type` لا يعرفه** بدل أن يتعطّل: هكذا أُضيف `scene` (§3.7) دون كسر العقد. **`item_id` هو ما يخزّنه نظام أحمد** لربط التقدّم والمحاولات بموضع الدرس.

### 3.1 `vocabulary`
```json
{
  "type": "vocabulary",
  "item_id": 101,
  "position": 1,
  "concept_id": 55,
  "lexeme": {
    "id": 88,
    "form": "преподаватель",
    "stressed_form": "преподава́тель",
    "pos": "noun",
    "gender": "m",
    "plural_form": "преподаватели",
    "transliteration": { "lat": "prepodavatel", "ar": "بريبادافاتيل" },
    "audio": { "asset_id": "aud_881", "url": "https://…", "duration_ms": 1100 }
  },
  "explanations": [
    { "lexeme_id": 201, "form": "مدرّس", "note": null },
    { "lexeme_id": 202, "form": "أستاذ جامعي", "note": null }
  ],
  "image": { "asset_id": "img_55", "url": "https://…" },
  "examples": [
    {
      "sentence_group_id": 900,
      "target": { "id": 1501, "text": "Наш преподаватель объясняет грамматику.",
                  "audio": { "asset_id": "aud_1501", "url": "https://…" } },
      "explain": { "id": 1502, "text": "مدرّسنا يشرح القواعد." },
      "target_lexeme_id": 88
    }
  ]
}
```

`explanations` **قائمة لا حقل مفرد**: المخطط يسمح بأكثر من lexeme لنفس `(concept_id, lang)` — `дядя` = خال/عم، `рука` = يد/ذراع. الترتيب يتبع `lexeme.position` ثم `id` عند التساوي (`ORDER BY position, id`)، والأول (`position = 1`) هو المعنى الرئيسي. الترتيب ثابت لكل زوج «مفهوم + لغة» ولا يتغيّر بحسب الدرس.

`target_lexeme_id` في المثال يخبر الواجهة أي كلمة تُظلَّل داخل الجملة.

`target.marked_text` (اختياري، القرار Д-34): نص الجملة نفسه مع وضع الجزء المتغيّر من الكلمة بين قوسين مربعين، مثل `Я уч[у́сь] в университе́т[е].`. يعيده الخادم كما هو والعميل يحلّل الأقواس ليرسم التسطير؛ `text` يبقى نظيفًا. القيمة `null` تعني أن الجملة بلا تمييز.

### 3.2 `verb`
```json
{
  "type": "verb",
  "item_id": 102,
  "position": 2,
  "concept_id": 60,
  "lexeme": {
    "id": 95, "form": "учиться", "stressed_form": "учи́ться", "pos": "verb",
    "audio": { "asset_id": "aud_95", "url": "https://…" }
  },
  "explanations": [ { "lexeme_id": 260, "form": "يدرس / يتعلّم" } ],
  "image": null,
  "profile": {
    "aspect": "нсв",
    "aspect_pair": { "lexeme_id": 96, "form": "научиться" },
    "reflexive": true,
    "government": "где? — предл. падеж"
  },
  "tenses_in_lesson": ["present", "past"],
  "forms": [
    { "id": 3001, "tense": "present", "person": 1, "number": "sg", "gender": null,
      "form": "учусь", "stressed_form": "учу́сь",
      "audio": { "asset_id": "aud_3001", "url": "https://…" } },
    { "id": 3007, "tense": "past", "person": null, "number": "sg", "gender": "f",
      "form": "училась", "stressed_form": "учи́лась", "audio": null }
  ],
  "examples": [ /* نفس شكل examples في vocabulary */ ]
}
```

`forms` يعيد **الصيغ المحددة لهذا الدرس فقط**، لا كل صيغ الفعل.

مصدر هذا التحديد هو `lesson_item.options` في قاعدة البيانات، لا استنتاج من المستوى:
```json
{ "tenses": ["present"], "persons": [1, 2], "numbers": ["sg"] }
```
فدرس قد يعلّم المضارع مع `я/ты` فقط. `options = NULL` يعني كل الصيغ المتاحة.
`tenses_in_lesson` حقل **مشتق** من `options` ويُعاد للراحة فقط؛ `forms` هي المصدر الموثوق.
جدول التصريف الكامل يُطلَب من `/api/v1/content/verbs/{lexeme_id}` عند تصفّح قاموس الأفعال.
الطبع البصري للجذع والنهاية مسؤولية الواجهة، لا تُخزَّن في قاعدة البيانات ولا تُرسَل في العقد.

### 3.3 `sentence`
```json
{
  "type": "sentence",
  "item_id": 103,
  "position": 3,
  "sentence_group_id": 905,
  "target": { "id": 1510, "text": "Я учусь в университете.",
              "audio": { "asset_id": "aud_1510", "url": "https://…" } },
  "explain": { "id": 1511, "text": "أنا أدرس في الجامعة." },
  "grammar_code": "case_prep_place"
}
```

### 3.4 `grammar`
```json
{
  "type": "grammar",
  "item_id": 104,
  "position": 4,
  "grammar_rule_id": 7,
  "code": "case_prep_place",
  "title_target": "Предложный падеж: место",
  "title_explain": "حالة الجر: المكان",
  "explanation_explain": "للدلالة على المكان نستخدم حرف الجر **в** أو **на** مع حالة الجر…",
  "explanation_format": "markdown_basic",
  "examples": [ /* نفس شكل examples */ ]
}
```

**تعريف `markdown_basic` — ملزم للطرفين:**

| مسموح | ممنوع |
|---|---|
| غامق `**` · مائل `*` · شفرة سطرية `` ` `` | عناوين `#` · جداول · روابط · صور |
| فقرات · أسطر جديدة | HTML خام بأي شكل · سكربتات |
| قوائم نقطية `-` ومرقّمة `1.` | اقتباسات `>` · خطوط فاصلة |

العميل يستخدم محلّلًا يسمح بهذه العناصر فقط ويهرّب ما عداها. الاسم وحده يُفسَّر بشكلين، والجدول يغلق ذلك ويغلق معه XSS.

### 3.5 `dialogue`
```json
{
  "type": "dialogue",
  "item_id": 105,
  "position": 5,
  "dialogue_id": 3,
  "title_target": "В деканате",
  "title_explain": "في العمادة",
  "audio": { "asset_id": "aud_dlg_3", "url": "https://…", "duration_ms": 41000 },
  "youtube_id": null,
  "lines": [
    { "position": 1, "speaker": "Студент",
      "target": { "id": 1600, "text": "Здравствуйте! Я хочу взять справку.",
                  "audio": { "asset_id": "aud_1600", "url": "https://…" } },
      "explain": { "id": 1601, "text": "مرحبًا! أريد أخذ إفادة." },
      "image": { "asset_id": "img_70", "url": "https://…", "width": 1600, "height": 900,
                 "alt_explain": "طالب أمام موظفة العمادة" },
      "speaker_point": { "x": 62.0, "y": 30.0 } }
  ]
}
```
الأسطر موسّعة داخل الاستجابة — بلا ذلك لا يمكن عرض الحوار ولا بناء الـShadowing بطلب واحد.

`image` و`speaker_point` اختياريان (003، القرار Д-45): مشهد السطر وموضع وجه المتكلّم عليه بالنسبة المئوية من العرض والارتفاع، من الزاوية العليا اليسرى. لا يُعكَس للعربية: النص يُعكَس، الصورة لا.

### 3.6 `exercise`
```json
{
  "type": "exercise",
  "item_id": 106,
  "position": 6,
  "exercise_id": 41,
  "exercise_type": "fill_blank",
  "answer_mode": "client",
  "prompt_target": "Я ___ в университете.",
  "prompt_explain": "أكمل الفراغ بالصيغة الصحيحة.",
  "hint_explain": "учиться",
  "options": [
    { "id": "a", "text_target": "учусь" },
    { "id": "b", "text_target": "учишься" },
    { "id": "c", "text_target": "учится" }
  ],
  "grammar_code": "verb_present_1sg",
  "validation": { "correct_option_id": "a" }
}
```

النوع `locate` (003، القرار Д-47) — «أين هذا في الصورة؟»: يحمل `image` و`spots` (النقاط المعروضة للاختيار)، و`validation` في وضع `client` هو `{ "correct_spot": 2 }`. الإجابة المرسلة إلى `/me/attempts` رقم النقطة.
```json
{ "type": "exercise", "item_id": 107, "position": 7, "exercise_id": 42,
  "exercise_type": "locate", "answer_mode": "client",
  "prompt_target": "Где доска?", "prompt_explain": "أين السبّورة؟",
  "image": { "asset_id": "img_55", "url": "https://…", "width": 1600, "height": 900,
             "alt_explain": "قاعة محاضرات" },
  "spots": [ { "position": 1, "x": 40.0, "y": 35.5 }, { "position": 2, "x": 71.0, "y": 20.0 } ],
  "validation": { "correct_spot": 2 } }
```

### 3.7 `scene` (003، القرار Д-46)
صورة تفاعلية بنقاط مرقّمة، كل نقطة كلمة من الدرس.
```json
{
  "type": "scene",
  "item_id": 100,
  "position": 1,
  "image": { "asset_id": "img_55", "url": "https://…", "width": 1600, "height": 900,
             "alt_explain": "قاعة محاضرات فيها سبّورة ومكتب" },
  "spots": [
    { "position": 1, "x": 40.0, "y": 35.5, "concept_id": 55,
      "lexeme_id": 88, "form": "доска", "stressed_form": "доска́",
      "explain": "سبّورة" }
  ]
}
```
كل نقطة تشير إلى مفهوم من الدرس نفسه (قاعدة في طبقة الخدمة). الدرس لا يُنشر إن كانت إحدى صوره بلا وصف بديل بالإنجليزية (القرار Д-32).

**`answer_mode` يفصل التدريب عن التقييم:**

| | `answer_mode: "client"` | `answer_mode: "server"` |
|---|---|---|
| الاستخدام | تمارين التدريب داخل الدرس | كل أسئلة `QUIZ` الرسمية |
| `validation` | يُرسَل — تصحيح فوري ويعمل دون اتصال | **لا يُرسَل إطلاقًا** |
| التصحيح | العميل يعرض النتيجة، ويرسل المحاولة للتسجيل | الخادم وحده |
| الدرجة | لا تدخل في تقييم رسمي | تدخل |

إرسال `validation` في وضع `server` ثغرة: الطالب يقرأ الإجابة من DevTools. لذلك أسئلة الاختبار **لا تأتي من هذا الـendpoint أصلًا** بل من `/api/v1/me/quizzes/{id}`.

> **قاعدة أمنية ملزمة:** `answer_mode: "client"` يسرّع تجربة المستخدم، ولا يفوّض الحكم. الـ`is_correct` القادم من العميل **يُعاد التحقق منه على الخادم** عند المزامنة قبل أن يدخل `mastery` أو `review_card` أو تقرير المدرس. العميل يعرض النتيجة؛ الخادم يقرّرها.

---

## 4. سياسة لغة الشرح

**ارتداد معلَن إلى الإنجليزية، لا ارتداد صامت** (القرار Д-37). أحد أسباب وجود المنصة أن الطالب الأجنبي لا يُجبَر على التعلّم عبر الإنجليزية؛ لذلك لا تحلّ الإنجليزية محل لغته إلا حين لا يوجد الشرح بلغته بعد، ويُعلَن ذلك في الاستجابة ليعرضه العميل للطالب.

الترتيب:
1. `explain_lang` المطلوبة متوفرة → تُستخدم.
2. غير متوفرة → تُستخدم `fallback_lang`: القيمة في الطلب، وإلا `user_account.fallback_lang` (افتراضيها `en`). **ويُعلَن ذلك** في `missing_explanations`، وعلى العميل أن يعرض تنبيهًا مثل «الترجمة إلى الفرنسية قيد الإضافة — تُعرض بالإنجليزية».
3. غير متوفرة في `fallback_lang` أيضًا، أو طُلب `fallback_lang=none` → الحقل `_explain` يعود `null`، والمحتوى الهدف يُعرَض كاملًا.

الارتداد **لكل حقل لا لكل استجابة**: قد يُترجَم عنوان الدرس ولا يُترجَم الشرح النحوي بعد.

في درس منشور لا تقع الحالة 3 إلا عند `fallback_lang=none`: لا يُنشر الدرس إلا إذا كان لكل عنصر نص روسي وترجمة إنجليزية (القرار Д-32). أما العربية والفرنسية فقد تنقصان، فتظهر الإنجليزية مكانهما مع الإعلان.

```json
"lang": {
  "target": "ru",
  "explain_requested": "fr",
  "explain_used": "fr",
  "fallback_lang": "en",
  "missing_explanations": [
    { "item_id": 104, "field": "explanation_explain", "requested_lang": "fr", "used_lang": "en" },
    { "item_id": 106, "field": "prompt_explain",      "requested_lang": "fr", "used_lang": null }
  ]
}
```

`used_lang: null` يعني: لا ترجمة ولا ارتداد — الواجهة تعرض الروسية وحدها بلا ادّعاء.

هذا لا يسبب `404` أبدًا: درس منشور بشرح ناقص يبقى `200`.

---

## 5. الصلاحيات وحالات الخطأ

| الحالة | الرد | `code` |
|---|---|---|
| نجاح | 200 | — |
| لم يتغيّر | 304 | — |
| درس غير موجود | 404 | `lesson_not_found` |
| درس `draft`/`review` والطالب ليس محررًا | **404** | `lesson_not_found` |
| رمز مفقود أو منتهٍ | 401 | `unauthorized` |
| `explain_lang` غير مدعومة | 400 | `unsupported_language` |
| `lesson_id` ليس رقمًا | 422 | `validation_error` |
| تجاوز حد الطلبات | 429 | `rate_limited` |

**404 لا 403** للمحتوى غير المنشور: الرد بـ403 يكشف وجود محتوى غير منشور بهذا المعرّف. المحرر يستخدم `/api/v1/content/editor/lessons/{id}` بعقد وصلاحيات مختلفة.

### شكل الخطأ الموحّد لكل الـAPI
```json
{
  "error": {
    "code": "unsupported_language",
    "message": "Language 'zh' is not supported.",
    "details": { "supported": ["ru", "ar", "en", "fr"] }
  }
}
```
`code` ثابت وقابل للترجمة في العميل. `message` للمطوّر. `details` قد يكون `{}`.

---

## 6. ما لا يعيده هذا الـendpoint

`progress` · `mastery` · `review_card` · `assignment` · `attempt` · أي شيء يخص المستخدم كمتعلّم.

كل ذلك من `/api/v1/me/*` عند أحمد. الواجهة تدمج الاثنين، والخادمان لا يتداخلان. هذا هو الحد الذي يجعل النظامين قابلين للتطوير بالتوازي.

---

## 7. تجميع الاستجابة — قاعدة تنفيذية

استجابة درس فيه 20 عنصرًا يجب ألا تولّد 21 استعلامًا:

1. استعلام واحد لـ`lesson` + `topic` + `level`.
2. استعلام واحد لـ`lesson_item` مرتّبًا.
3. تجميع المعرّفات حسب النوع، ثم **استعلام واحد لكل نوع** بـ`WHERE id = ANY($1)`.
4. تجميع الاستجابة في طبقة الخدمة.

سقف ثابت ≈ 8 استعلامات مهما كبر الدرس. شكل قاعدة البيانات لا يُسلَّم للعميل كما هو: `Model → Service → Pydantic → JSON`.

---

## 8. مخططات Pydantic v2

```python
from typing import Annotated, Literal, Union
from pydantic import BaseModel, Field

LangCode = Literal["ru", "ar", "en", "fr"]


class Media(BaseModel):
    asset_id: str
    url: str
    duration_ms: int | None = None


class Image(Media):                   # 003: كل الحقول الجديدة اختيارية
    width: int | None = None
    height: int | None = None
    alt_explain: str | None = None


class Point(BaseModel):               # نسبة مئوية 0–100
    x: float
    y: float


class ImageSpot(Point):
    position: int


class TargetText(BaseModel):
    id: int
    text: str
    marked_text: str | None = None   # Д-34: [..] حول الجزء المتغيّر
    audio: Media | None = None


class ExplainText(BaseModel):
    id: int
    text: str


class Example(BaseModel):
    sentence_group_id: int
    target: TargetText
    explain: ExplainText | None = None
    target_lexeme_id: int | None = None


class Explanation(BaseModel):
    lexeme_id: int
    form: str
    note: str | None = None


class Lexeme(BaseModel):
    id: int
    form: str
    stressed_form: str | None = None
    pos: str
    gender: Literal["m", "f", "n"] | None = None
    plural_form: str | None = None
    transliteration: dict[str, str] = Field(default_factory=dict)
    audio: Media | None = None


class ItemBase(BaseModel):
    item_id: int
    position: int


class VocabularyItem(ItemBase):
    type: Literal["vocabulary"] = "vocabulary"
    concept_id: int
    lexeme: Lexeme
    explanations: list[Explanation] = Field(default_factory=list)
    image: Image | None = None
    examples: list[Example] = Field(default_factory=list)


class VerbProfile(BaseModel):
    aspect: Literal["нсв", "св"]
    aspect_pair: dict | None = None
    reflexive: bool
    government: str | None = None


class VerbForm(BaseModel):
    id: int
    tense: Literal["present", "past", "future"]
    person: int | None = None
    number: Literal["sg", "pl"]
    gender: Literal["m", "f", "n"] | None = None
    form: str
    stressed_form: str | None = None
    audio: Media | None = None


class VerbItem(ItemBase):
    type: Literal["verb"] = "verb"
    concept_id: int
    lexeme: Lexeme
    explanations: list[Explanation] = Field(default_factory=list)
    image: Image | None = None
    profile: VerbProfile
    tenses_in_lesson: list[str]
    forms: list[VerbForm]
    examples: list[Example] = Field(default_factory=list)


class SentenceItem(ItemBase):
    type: Literal["sentence"] = "sentence"
    sentence_group_id: int
    target: TargetText
    explain: ExplainText | None = None
    grammar_code: str | None = None


class GrammarItem(ItemBase):
    type: Literal["grammar"] = "grammar"
    grammar_rule_id: int
    code: str
    title_target: str
    title_explain: str | None = None
    explanation_explain: str | None = None
    explanation_format: Literal["markdown_basic"] = "markdown_basic"
    examples: list[Example] = Field(default_factory=list)


class DialogueLine(BaseModel):
    position: int
    speaker: str
    target: TargetText
    explain: ExplainText | None = None
    image: Image | None = None
    speaker_point: Point | None = None


class DialogueItem(ItemBase):
    type: Literal["dialogue"] = "dialogue"
    dialogue_id: int
    title_target: str
    title_explain: str | None = None
    audio: Media | None = None
    youtube_id: str | None = None
    lines: list[DialogueLine]


class ExerciseOption(BaseModel):
    id: str
    text_target: str | None = None
    text_explain: str | None = None  # 10.11.2026, see api-contract-v2.md
    image: Image | None = None


class ExerciseItem(ItemBase):
    type: Literal["exercise"] = "exercise"
    exercise_id: int
    exercise_type: Literal["mcq", "fill_blank", "match", "order", "listen",
                           "conjugation", "locate"]
    answer_mode: Literal["client", "server"]
    prompt_target: str | None = None
    prompt_explain: str | None = None
    hint_explain: str | None = None
    options: list[ExerciseOption] = Field(default_factory=list)
    grammar_code: str | None = None
    validation: dict | None = None   # يُملأ فقط عندما answer_mode == "client"
    image: Image | None = None       # إلزامي لـ locate
    spots: list[ImageSpot] = Field(default_factory=list)


class SceneSpot(ImageSpot):
    concept_id: int
    lexeme_id: int
    form: str
    stressed_form: str | None = None
    explain: str | None = None


class SceneItem(ItemBase):
    type: Literal["scene"] = "scene"
    image: Image
    spots: list[SceneSpot]


LessonItem = Annotated[
    Union[VocabularyItem, VerbItem, SentenceItem,
          GrammarItem, DialogueItem, ExerciseItem, SceneItem],
    Field(discriminator="type"),
]


class MissingExplanation(BaseModel):
    item_id: int | None = None   # null = поле самого урока, см. field
    field: str
    requested_lang: LangCode
    used_lang: LangCode | None = None


class LangInfo(BaseModel):
    target: LangCode
    explain_requested: LangCode
    explain_used: LangCode | None = None
    fallback_lang: LangCode | None = None
    missing_explanations: list[MissingExplanation] = Field(default_factory=list)


class LevelRef(BaseModel):
    code: str
    title_target: str
    title_explain: str | None = None


class TopicRef(BaseModel):
    id: int
    slug: str
    title_target: str
    title_explain: str | None = None


class LessonResponse(BaseModel):
    lesson_id: int
    revision: int
    published_at: str
    level: LevelRef
    topic: TopicRef
    title_target: str
    title_explain: str | None = None
    objective_explain: str | None = None
    cover_image: Image | None = None
    lang: LangInfo
    items: list[LessonItem]
```

`Field(discriminator="type")` يجعل FastAPI يولّد اتحادًا مميَّزًا صحيحًا في OpenAPI، فيستطيع أحمد توليد أنواع العميل تلقائيًا بدل كتابتها يدويًا.

---

## 9. الخطوة التالية بعد الاعتماد

1. `LessonResponse` في `server/content/schemas.py` — كما هي أعلاه.
2. نماذج SQLAlchemy للـ29 جدولًا.
3. `alembic revision 001_initial`.
4. سكربت استيراد الـ75 كلمة → `concept` + `lexeme` + `sentence`.
5. تنفيذ الـendpoint + **اختبار العقد**.

**اختبار العقد ليس مقارنة بايتية مع ملف JSON.** روابط الوسائط presigned وتتغير، والطوابع الزمنية ديناميكية، فالمقارنة الحرفية ستفشل يوميًا بلا سبب حقيقي. الاختبار الصحيح:

- بيانات ثابتة (fixture) في قاعدة اختبار.
- تحقق من المخطط: `LessonResponse.model_validate(response.json())` — يكشف أي حقل ناقص أو نوع تغيّر.
- تحقق من الترتيب: `[i["position"] for i in items]` متتابع، وأنواع العناصر بالترتيب المتوقع.
- تحقق من القيم الثابتة المهمة: `lesson_id`, `revision`, `forms` المحددة، `lang.explain_used`.
- **mock لمولّد روابط الوسائط**، أو استثناء `url` من المقارنة والاكتفاء بوجود `asset_id`.
- حالات سلبية: درس `draft` لطالب → 404؛ لغة غير مدعومة → 400؛ `If-None-Match` مطابق → 304.

---

## 10. سجل تغييرات العقد

| # | التغيير | كاسر؟ | التاريخ |
|---|---|---|---|
| 1 | الإصدار الأول | — | — |
| 2 | `forms` تُشتق من `lesson_item.options`؛ `tenses_in_lesson` حقل مشتق | لا | — |
| 3 | تعريف `markdown_basic` بجدول صريح | لا | — |
| 4 | `requested_lang` في `missing_explanations` | نعم (حقل إلزامي جديد) | — |
| 5 | إعادة التحقق الخادمي من `is_correct` في وضع `client` | لا | — |
| 6 | الارتداد إلى `fallback_lang` (افتراضيًا `en`) معلَن بدل `none`؛ §4 | لا (يغيّر السلوك الافتراضي لا الأنواع) | 2026-11-03 |
| 7 | `target.marked_text` اختياري في كل نص جملة | لا | 2026-11-03 |
| 8 | ترتيب `explanations` يتبع `lexeme.position` (كان العقد يعد به ولا عمود له) | لا | 2026-11-03 |
| 9 | `app_user` → `user_account` في جدول المعاملات | لا | 2026-11-03 |
| 12 | تصحيح السجل رقم 10: `scene` و`locate` كاسران للمستهلك القديم. ينتقلان إلى `/api/v2/` (ADR 0003)، و`/api/v1/` لا يعيدهما | نعم | 2026-11-07 |
| 11 | `MissingExplanation.item_id` اختياري: `null` مع `field = "cover_image.alt_explain"` يعني غلاف الدرس (R7) | لا | 2026-11-07 |
| 10 | الهجرة 003: كائن `Image` (`width`، `height`، `alt_explain`)، `cover_image`، صورة السطر و`speaker_point`، النوع `locate`، العنصر `scene`؛ وقاعدة «تجاهل `type` المجهول» | لا (حقول اختيارية ونوع جديد) | 2026-11-05 |
