# مخطط قاعدة البيانات V1 — مجمَّد

منصة تعلّم الروسية للطلاب الأجانب · 31 جدولًا (29 + جدولا الصور في 003) · PostgreSQL 15+

> **الحالة: Frozen.** أي تعديل بعد اليوم يحتاج سببًا من التنفيذ لا من إعادة التفكير، ويُسجَّل في سجل التغييرات أسفل الوثيقة.

---

## 1. قواعد ملزمة للطرفين

1. جداول المحتوى **لا تشير أبدًا** إلى جداول المتعلّم.
2. جداول المتعلّم تشير إلى المحتوى بمفتاح أجنبي **للقراءة فقط**.
3. الاستثناء الوحيد: جداول المحتوى تشير إلى `user_account` لتسجيل المؤلف والمراجع (هوية، لا بيانات تعلّم).
4. كل تغيير في جدول على الحدود (`user_account`, `lexeme`, `lesson`, `exercise`, `verb_form`, `grammar_rule`) يُبلَّغ للطرف الآخر قبل الـmigration.
5. سلسلة Alembic **واحدة** للمشروع كله.

---

## 2. اتفاقيات عامة

| البند | القرار | السبب |
|---|---|---|
| اسم الجدول | مفرد، snake_case: `attempt_answer` | اتساق |
| `group` و`user` | `study_group` و`user_account` | كلمتان محجوزتان في SQL |
| المفتاح الأساسي | `bigint GENERATED ALWAYS AS IDENTITY` | فهارس أصغر وأسرع من uuid العشوائي، و`attempt_answer` جدول عالي الكتابة |
| المفاتيح الأجنبية | `<table>_id` | `verb_lexeme_id` استثناء موثَّق: يشير إلى `lexeme` بدور محدد |
| الوقت | `timestamptz` دائمًا، UTC | `timestamp` بلا منطقة يفسد أي تقرير |
| النص | `text` لا `varchar(n)` | لا فرق في الأداء، وتغيير الطول يصير migration |
| JSON | `jsonb` لا `json` | فهرسة وبحث |
| الحالات والأنواع | `text` + `CHECK` (أو DOMAIN) لا `ENUM` أصلي | حذف قيمة من ENUM الأصلي يتطلب إعادة بناء النوع |
| اللغة | `DOMAIN lang_code` | تعريف واحد لكل الجداول |
| اللاحقات | `_at` للوقت · `is_`/`can_` للمنطقي · `_key` للتخزين · `_snapshot` للمجمَّد · `_code` لقيمة من مجموعة مغلقة |
| القيم الفارغة | `NOT NULL` هو الافتراضي؛ كل عمود nullable يحتاج سببًا | |

```sql
CREATE DOMAIN lang_code AS text
  CHECK (VALUE IN ('ru','ar','en','fr'));
```

إضافة الصينية = سطر واحد في migration واحد.

---

## 3. جدول المطابقة — 29 جدولًا

### core (1)
| الجدول | المالك | الدور في الشريحة العمودية |
|---|---|---|
| `user_account` | أحمد (يقرأه الاثنان) | خطوة 2 — التسجيل |

### content — Хамад (15)
| الجدول | يشير إلى | الدور |
|---|---|---|
| `level` | — | هيكل المنهج |
| `topic` | level | هيكل المنهج |
| `lesson` | topic, user_account | خطوة 4 |
| `lesson_item` | lesson + مرجع واحد | خطوة 4 |
| `concept` | topic, level | — |
| `lexeme` | concept | خطوة 4 |
| `sentence` | level | خطوة 4 |
| `lexeme_sentence` | lexeme, sentence | خطوة 4 |
| `verb_profile` | lexeme | خطوة 4 |
| `verb_form` | lexeme | خطوة 4، 5 |
| `grammar_rule` | level | خطوة 7 |
| `dialogue` | topic | — |
| `dialogue_line` | dialogue | — |
| `exercise` | grammar_rule, topic, lesson | خطوة 5 |
| `content_review` | lesson, user_account | سير الاعتماد |

### learner — Ахмед (13)
| الجدول | يشير إلى | الدور |
|---|---|---|
| `study_group` | user_account | خطوة 1 |
| `group_invite` | study_group, user_account | خطوة 1، 2 |
| `group_member` | study_group, user_account | خطوة 2 |
| `learning_list` | user_account, study_group | خطوة 3 |
| `list_item` | learning_list, lexeme | خطوة 3 |
| `assignment` | study_group + مرجع واحد | خطوة 3 |
| `assignment_user` | assignment, user_account | خطوة 3 |
| `attempt` | user_account, quiz | خطوة 6 |
| `attempt_answer` | attempt, quiz_question, exercise | خطوة 6، 7 |
| `lesson_progress` | user_account, lesson | خطوة 4 |
| `review_card` | user_account + مرجع واحد | خطوة 8 |
| `quiz` | user_account, study_group | خطوة 10 |
| `quiz_question` | quiz, exercise | خطوة 10 |

---

## 4. تفاصيل الجداول المحورية

### user_account
`id` · `email` UNIQUE · `password_hash` · `full_name` · `role` text CHECK(student, teacher, editor, admin) · `can_review_content` bool default false · `native_lang` text (أي لغة، كود ISO من حرفين أو ثلاثة) · `ui_lang` lang_code · `explain_lang` lang_code · `target_lang` lang_code default 'ru' · `fallback_lang` lang_code default 'en' · `timezone` text default 'Europe/Moscow' · `is_active` bool · `created_at`

لا تكتبوا `"ru"` في الكود. اقرأوه من `target_lang`.

قيود اللغة (الهجرة 002): `native_lang ~ '^[a-z]{2,3}$'`، و`explain_lang <> target_lang` **للطلاب فقط** (المدرس يحتفظ بـ`explain_lang = 'ru'`)، و`fallback_lang <> target_lang`. `native_lang` خارج الـdomain عمدًا: وظيفته إحصاء لغات الطلاب لاختيار اللغة التالية للإضافة (Д-38)، لا اختيار لغة الشرح.

### lesson
`id` · `topic_id` FK · `slug` · `title` jsonb · `objective` jsonb · `position` · `status` CHECK(draft, review, published) · `revision` int default 1 · `author_id` FK · `published_at` null
UNIQUE(`topic_id`, `slug`)

`revision` يُعطى عند إنشاء نسخة جديدة، لا عند النشر: حين يفتح المحرّر نسخة للتعديل (Д-18)، أو حين يُستورد ملف الدرس برقم نسخة أعلى (Д-60). `attempt.lesson_revision` يسجّله، فيبقى معروفًا أي نسخة درسها الطالب. و`lesson_progress.lesson_revision` يسجّل النسخة التي حصل عليها الطالب على نتيجته (الهجرة 004، Д-61)، فسُدّت الفجوة F1.

### lesson_item
`id` · `lesson_id` FK · `position` · `item_type` CHECK · ثم `lexeme_id`, `sentence_id`, `grammar_rule_id`, `dialogue_id`, `exercise_id` — كلها nullable مع:
```sql
CHECK (num_nonnulls(lexeme_id, sentence_id, grammar_rule_id,
                    dialogue_id, exercise_id) = 1)
```
`options` jsonb null · UNIQUE(`lesson_id`, `position`) — يمنع ترتيبين متطابقين.

`options` يحدد **نطاق المحتوى المعروض في هذا الدرس** حين يكون العنصر جزءًا من كيان أكبر:
```json
{ "tenses": ["present"], "persons": [1, 2], "numbers": ["sg"] }
```
`NULL` = كل المتاح. بدونه لا يستطيع الخادم معرفة أن درس Pre-A1 يعرض `я/ты` فقط، وكان سيضطر لتخمينها من المستوى. اختير `jsonb` هنا لأن المفاتيح تختلف باختلاف نوع العنصر، والبديل جدولٌ كامل لخدمة حالة واحدة.

أعمدة منفصلة بدل `ref_id` متعدد الأنواع: قاعدة البيانات تفرض التكامل المرجعي، وهو ما يعجز عنه المرجع الـpolymorphic.

### lexeme
`id` · `concept_id` FK · `lang` lang_code · `form` · `stressed_form` null · `pos` CHECK · `gender` null · `plural_form` null · `transliteration` jsonb null · `audio_key` null · `search_form` (عمود مولَّد من `search_norm(form)`، انظر §6.6) · `position` smallint default 1 · `note` null
UNIQUE(`concept_id`, `lang`, `form`) · CHECK(`position > 0`)

`position`: ترتيب معاني المفهوم الواحد في اللغة الواحدة (`дядя` ← خال=1، عم=2). بلا UNIQUE عمدًا، والفرز `ORDER BY position, id`.
قيد النبر على `lexeme` و`verb_form` و`sentence`: العمود العادي لا يحوي المحرف U+0301، والعمود المنبَّر بعد حذفه يساوي العادي.
`sentence.marked_text` (اختياري): الجزء المتغيّر بين `[ ]`؛ بعد حذف الأقواس والنبر يساوي `text` (Д-34).

### verb_form
`id` · `verb_lexeme_id` FK · `tense` CHECK(present, past, future) · `person` int null · `number` CHECK(sg, pl) · `gender` null · `form` · `stressed_form` · `audio_key` null · `is_generated` bool · `is_verified` bool

المضارع: `person` مملوء، `gender` = NULL. الماضي: العكس.

```sql
CONSTRAINT verb_form_uniq
  UNIQUE NULLS NOT DISTINCT (verb_lexeme_id, tense, person, number, gender)
```

**هذا القيد هو أخطر تفصيل في المخطط كله** — انظر §5.1.

### attempt / attempt_answer
`attempt`: `id` · `user_id` FK · `kind` CHECK(quiz, practice, review) · `status` CHECK(in_progress, submitted, abandoned) · `quiz_id` FK null · `lesson_id` FK null · `lesson_revision` null · `score` null · `started_at` · `completed_at` null

`attempt_answer`: `id` · `attempt_id` FK · `client_token` uuid · `quiz_question_id` FK null · `exercise_id` FK null · `lexeme_id` FK null · `verb_form_id` FK null · `grammar_code` text null (نسخة) · `error_code` text null · `is_correct` bool · `answer` jsonb · `question_snapshot` jsonb · `duration_ms` null · `answered_at`

`grammar_code` منسوخ لا مقروء بـJOIN: تحليل الضعف يصير تجميعًا على جدول واحد، والسجل التاريخي يبقى صحيحًا لو عُدِّل التمرين.
`question_snapshot` يحفظ ما رآه هذا الطالب فعلًا — لا يكفي أن يُحفَظ في `quiz_question`، لأن المدرس قد يعدّل الاختبار بعد أن حلّه بعضهم.

### review_card
`id` · `user_id` FK · `card_type` CHECK(meaning, verb_conjugation, grammar) · `lexeme_id` null · `verb_form_id` null · `grammar_rule_id` null · `ease` numeric(3,2) default 2.50 · `interval_days` int default 0 · `repetitions` int default 0 · `lapses` int default 0 · `due_at` timestamptz · `last_reviewed_at` null

```sql
CHECK (num_nonnulls(lexeme_id, verb_form_id, grammar_rule_id) = 1)
```
`due_at` بـ`timestamptz` لا `date` (§5.5).

### assignment
`id` · `study_group_id` FK · `teacher_id` FK · `lesson_id` null · `learning_list_id` null · `quiz_id` null · `title` · `description` null · `due_at` null · `created_at`
```sql
CHECK (num_nonnulls(lesson_id, learning_list_id, quiz_id) = 1)
```

### باقي الجداول
`level`, `topic`, `concept`, `sentence`, `lexeme_sentence`, `verb_profile`, `grammar_rule`, `dialogue`, `dialogue_line`, `exercise`, `content_review`, `study_group`, `group_invite`, `group_member`, `learning_list`, `list_item`, `assignment_user`, `lesson_progress`, `quiz`, `quiz_question` — بحقولها المتفق عليها، وكلها تخضع لاتفاقيات §2 وقيود §5.

---

# التدقيق الهندسي

## 5. سلامة البيانات

### 5.1 فخ NULL في قيود UNIQUE — الأخطر

في PostgreSQL، `NULL ≠ NULL` داخل الفهرس الفريد. قيد `UNIQUE(verb_lexeme_id, tense, person, number, gender)` العادي **يسمح بتكرار كل صيغ الماضي** لأن `person` فيها NULL:

```
(говорить, past, NULL, sg, m) ← يُقبَل
(говорить, past, NULL, sg, m) ← يُقبَل مرة أخرى!
```

النتيجة: صيغ مكررة في جدول التصريف، يكتشفها الطالب أثناء التدريب لا أنتم. الحل `UNIQUE NULLS NOT DISTINCT` (متاح من PG 15). إن اضطررتم لنسخة أقدم:

```sql
CREATE UNIQUE INDEX verb_form_uniq ON verb_form (
  verb_lexeme_id, tense, COALESCE(person, 0), number, COALESCE(gender, '-')
);
```

نفس الفخ ينطبق على `review_card` بمرجعه الثلاثي. الحل هنا فهارس فريدة جزئية:

```sql
CREATE UNIQUE INDEX review_card_lexeme_uniq ON review_card (user_id, lexeme_id, card_type)
  WHERE lexeme_id IS NOT NULL;
CREATE UNIQUE INDEX review_card_verbform_uniq ON review_card (user_id, verb_form_id, card_type)
  WHERE verb_form_id IS NOT NULL;
CREATE UNIQUE INDEX review_card_grammar_uniq ON review_card (user_id, grammar_rule_id, card_type)
  WHERE grammar_rule_id IS NOT NULL;
```

### 5.2 سلوك الحذف — لم يُناقَش أصلًا

كل مفتاح أجنبي يحتاج قرار `ON DELETE` صريحًا. الافتراضي (`NO ACTION`) سيجعل حذف كلمة واحدة يفشل برسالة غامضة بعد شهور.

| العلاقة | القرار | السبب |
|---|---|---|
| `lesson_item` → `lesson` | CASCADE | العنصر لا معنى له بلا درسه |
| `list_item` → `learning_list` | CASCADE | |
| `quiz_question` → `quiz` | CASCADE | |
| `attempt_answer` → `attempt` | CASCADE | |
| `group_member` → `study_group` | CASCADE | |
| `dialogue_line` → `dialogue` | CASCADE | |
| `verb_form` / `verb_profile` → `lexeme` | CASCADE | ملحق الفعل |
| `attempt_answer` → `lexeme` / `verb_form` / `exercise` | **SET NULL** | السجل التاريخي يبقى؛ `question_snapshot` و`grammar_code` يحفظان المعنى |
| `review_card` → المحتوى | CASCADE | البطاقة بلا محتواها لا معنى لها |
| `lesson_progress` → `lesson` | CASCADE | |
| `list_item` → `lexeme` | RESTRICT | حذف كلمة في قائمة مدرس يجب أن يُمنع صراحة |
| `lesson_item` → المحتوى | RESTRICT | يمنع حذف كلمة مستخدَمة في درس منشور |
| أي شيء → `user_account` | RESTRICT | المستخدم يُعطَّل (`is_active=false`) ولا يُحذف |

القاعدة العامة: **CASCADE للأبناء، RESTRICT للمحتوى المستخدَم، SET NULL للسجل التاريخي.**

### 5.3 منع الإجابة المكررة

الطالب يضغط مرتين، أو يتقطع الاتصال فيعيد الإرسال. بلا قيد ستُحسَب إجابتان:

الحل العام يغطي الاختبار والتدريب الحر معًا: **`client_token`** يولّده العميل لكل إجابة (uuid)، فريد داخل المحاولة.

```sql
ALTER TABLE attempt_answer ADD COLUMN client_token uuid NOT NULL;
CREATE UNIQUE INDEX attempt_answer_token_uniq ON attempt_answer (attempt_id, client_token);

-- وللاختبار تحديدًا: سؤال واحد = صف واحد
CREATE UNIQUE INDEX attempt_answer_question_uniq
  ON attempt_answer (attempt_id, quiz_question_id)
  WHERE quiz_question_id IS NOT NULL;
```

قيد `quiz_question_id` وحده لا يغطي التدريب الحر (حيث القيمة NULL)، و`client_token` يغطيه.

**سلوك التعارض يتبع حالة المحاولة:**
- `attempt.status = 'in_progress'` → `ON CONFLICT (attempt_id, quiz_question_id) DO UPDATE` — الطالب يغيّر اختياره قبل التسليم، فتُحفظ الإجابة الأخيرة.
- `attempt.status = 'submitted'` → المحاولة مقفلة؛ الخدمة ترفض بـ409 ولا تكتب شيئًا.
- تكرار بنفس `client_token` → `DO NOTHING` (إعادة إرسال بعد انقطاع الشبكة).

لذلك يحتاج `attempt` عمود `status` CHECK(in_progress, submitted, abandoned) — وهو مضاف إلى تعريف الجدول أعلاه.

### 5.4 قيود منطقية إضافية

```sql
ALTER TABLE attempt        ADD CHECK (completed_at IS NULL OR completed_at >= started_at);
ALTER TABLE review_card    ADD CHECK (ease BETWEEN 1.30 AND 3.00);
ALTER TABLE review_card    ADD CHECK (interval_days >= 0 AND repetitions >= 0);
ALTER TABLE group_invite   ADD CHECK (uses_count <= max_uses);
ALTER TABLE lesson         ADD CHECK ((status = 'published') = (published_at IS NOT NULL));
ALTER TABLE verb_form      ADD CHECK (
  (tense = 'present' AND person IS NOT NULL AND gender IS NULL) OR
  (tense = 'past'    AND person IS NULL     AND (number = 'pl' OR gender IS NOT NULL)) OR
  (tense = 'future'  AND person IS NOT NULL AND gender IS NULL));
```

القيد الأخير يمنع إدخال صيغة ماضٍ بشخص — وهو أكثر خطأ محتمل عند توليد التصريفات.

### 5.5 المناطق الزمنية

`due_at` بـ`date` يعني «اليوم» بحسب من؟ الطلاب أجانب وقد يدرسون من بلدانهم في العطلات. القرار: `timestamptz` + عمود `timezone` في `user_account`، وحساب «مراجعة اليوم» بـ:

```sql
WHERE due_at < (now() AT TIME ZONE u.timezone)::date + interval '1 day'
```

---

## 6. أداء الاستعلام

### 6.1 فهارس المفاتيح الأجنبية

**PostgreSQL لا ينشئ فهرسًا للمفتاح الأجنبي تلقائيًا.** بلا هذه الفهارس يصير كل حذف في الجدول الأب فحصًا كاملًا للجدول الابن، وكل JOIN بطيئًا:

```sql
CREATE INDEX ON lesson_item      (lesson_id, position);
CREATE INDEX ON lexeme           (concept_id, lang, position);
CREATE INDEX ON lexeme_sentence  (lexeme_id);
CREATE INDEX ON lexeme_sentence  (sentence_id);
CREATE INDEX ON attempt          (user_id, started_at DESC);
CREATE INDEX ON group_member     (user_id);
CREATE INDEX ON group_member     (study_group_id);
CREATE INDEX ON list_item        (learning_list_id, position);
CREATE INDEX ON quiz_question    (quiz_id, position);
CREATE INDEX ON assignment_user  (user_id, status);
CREATE INDEX ON lesson_progress  (user_id, status);
CREATE INDEX ON content_review   (lesson_id, created_at DESC);
```

> **تعديل 002:** حُذفت ستة فهارس كانت بادئةً لقيد UNIQUE في الجدول نفسه (`verb_form` و`attempt_answer` و`sentence` و`topic` و`grammar_rule` و`study_group`)، واستُبدل `(concept_id, lang)` بـ`(concept_id, lang, position)`. قيد UNIQUE يملك فهرسه الخاص ويخدم أي بحث بأعمدته الأولى. اختبار التدقيق صار يفحص القيود أيضًا.

### 6.2 فهارس الاستعلامين الأكثر تكرارًا

تحليل الضعف — فهرس جزئي على الأخطاء فقط، أصغر وأسرع:

```sql
CREATE INDEX attempt_answer_errors
  ON attempt_answer (user_id, grammar_code, answered_at)
  WHERE NOT is_correct;
```

**بلا** نسخ `user_id` في `attempt_answer`، يصير الفهرس على `(grammar_code, answered_at) WHERE NOT is_correct` مع JOIN إلى `attempt`. بحجم بيانات V1 (~135 ألف صف) هذا كافٍ تمامًا.

> **قرار مؤجَّل بقياس:** Добавление `user_id` в `attempt_answer` допускается как оптимизация после анализа фактических запросов.
>
> إن ثبتت الحاجة بـ`EXPLAIN (ANALYZE, BUFFERS)`، فالنسخ يُنفَّذ بالشكل الذي يفرض الاتساق على قاعدة البيانات لا على التطبيق:
> ```sql
> ALTER TABLE attempt ADD CONSTRAINT attempt_id_user_uniq UNIQUE (id, user_id);
> ALTER TABLE attempt_answer
>   ADD FOREIGN KEY (attempt_id, user_id) REFERENCES attempt (id, user_id);
> ```
> هكذا يستحيل أن يختلف `attempt.user_id` عن `attempt_answer.user_id`. والمقارنة قبل/بعد تصير مادة قياس حقيقية لفقرة «Тестирование».

مراجعة اليوم:
```sql
CREATE INDEX review_card_due ON review_card (user_id, due_at)
  INCLUDE (card_type, lexeme_id, verb_form_id);
```

### 6.3 الاستعلام المحوري

```sql
SELECT grammar_code,
       count(*)                               AS attempts,
       count(*) FILTER (WHERE NOT is_correct) AS errors,
       round(avg((NOT is_correct)::int)::numeric, 2) AS error_rate
FROM   attempt_answer
WHERE  user_id = $1
  AND  grammar_code IS NOT NULL
  AND  answered_at > now() - interval '30 days'
GROUP  BY grammar_code
HAVING count(*) >= 5
ORDER  BY error_rate DESC;
```

بتبديل `user_id = $1` بـ`user_id = ANY($1)` يعطي تقرير المجموعة. **دالة واحدة تخدم الطالب والمدرس.**

### 6.4 مشكلة N+1 في تجميع الدرس

درس فيه 20 عنصرًا يجب ألا يولّد 21 استعلامًا. الخدمة تقرأ `lesson_item` مرة، تجمع المعرّفات حسب النوع، ثم **استعلام واحد لكل نوع** (`WHERE id = ANY($1)`) — خمسة استعلامات كحد أقصى مهما كبر الدرس. هذا هو السبب المعماري لوجود طبقة خدمة بين النموذج والاستجابة.

### 6.5 الترقيم بالمفتاح لا بـ OFFSET

سجل محاولات الطالب سيطول. `OFFSET 5000` يقرأ 5000 صف ويرميها:

```sql
WHERE user_id = $1 AND (answered_at, id) < ($2, $3)
ORDER BY answered_at DESC, id DESC LIMIT 50;
```

### 6.6 بحث القاموس — ثلاث لغات

قسم `Словарь` يحتاج بحثًا. الروسية تفرض ثلاث مشاكل: حرف **ё** مقابل **е** (المستخدم يكتب `еж` والكلمة مخزّنة `ёж`)، علامة الشدة في `stressed_form` (`сто́л` فيه محرف تركيبي غير مرئي)، وحالة الأحرف.

> **تعديل 002 (القرار Д-40):** التعبير أدناه حلّت محلّه دالة `search_norm(form)` التي تغطي الروسية والفرنسية والعربية. التعريف الكامل في `migrations/versions/002_search_lang_integrity.py`. ما يلي هو الأصل الروسي، يُترك لتوثيق سبب `й ≠ и`.

```sql
ALTER TABLE lexeme ADD COLUMN search_form text
  GENERATED ALWAYS AS (search_norm(form)) STORED;

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX lexeme_search_trgm ON lexeme USING gin (search_form gin_trgm_ops);
```

**للروسية فقط `ё → е`.** لا تطبّعوا `й → и`: حرفان مختلفان، والتطبيع يجعل `мой` تطابق `мои`.

الفرنسية: حروف مثل `é è ê ç ï` وربطات `œ æ` تُطبَّع (`cafe` تجد `café`، `soeur` تجد `sœur`). العربية: تُحذف الحركات والتطويل، وتُوحَّد الألف بأنواعها، و`ة→ه`، و`ى→ي`. أداة «ال» التعريف **لا** تُحذف (تحتاج محلّلًا صرفيًا)؛ تُدخَل الكلمة في القاموس بلا أداة.

`lower()` و`translate()` كلاهما `IMMUTABLE` فيصلحان في عمود مولَّد. أما `unaccent()` فهو `STABLE` (يعتمد على قاموس) ولا يصلح هنا — إن احتجتم تطبيعًا أعقد، احسبوه في طبقة الخدمة أو بـtrigger.

علامة الشدة لا تدخل البحث أصلًا لأنها في `stressed_form` لا في `form`؛ الأول للعرض التعليمي والثاني للبحث والمقارنة.

والشرط: **نفس دالة التطبيع تُطبَّق على مدخل المستخدم** — اكتبوها في مكان واحد (`normalize_search(text)`) ونادوها من الطرفين. بلا هذا سيشكو المستخدمون من «البحث لا يجد الكلمة» وستظنون أن المشكلة في الواجهة.

**فخ:** `CREATE OR REPLACE FUNCTION` لا يعيد حساب القيم المخزَّنة في العمود المولَّد. أي تعديل على `search_norm` يلزمه إعادة بناء العمود في الهجرة نفسها (في PostgreSQL 16 يعني حذف العمود وفهرسه وإنشاءهما من جديد). يتحقق منه اختبار يقارن `search_form` بـ`search_norm(form)` على كل الصفوف.

**قاعدة البيانات يجب أن تُنشأ بـlocale من نوع UTF-8.** مع `C` تعيد `pg_trgm` مجموعة فارغة للروسية والعربية و`lower('Ё')` تبقى `Ё`، فيموت البحث بلا خطأ.

---

## 7. التزامن والأقفال

### 7.1 سباق كود الدعوة

عشرون طالبًا يفتحون الرابط في نفس الدقيقة. قراءة ثم تعديل (`SELECT uses_count` ثم `UPDATE`) تسمح بتجاوز الحد:

```sql
UPDATE group_invite
   SET uses_count = uses_count + 1
 WHERE token = $1 AND is_active
   AND uses_count < max_uses
   AND (expires_at IS NULL OR expires_at > now())
RETURNING study_group_id;
```

صفر صفوف = الرابط منتهٍ أو ممتلئ. عملية ذرّية واحدة، بلا قفل صريح.

### 7.2 الهجرات دون توقف

```sql
SET lock_timeout = '3s';          -- في بداية كل migration
CREATE INDEX CONCURRENTLY ...;    -- خارج transaction
```
إضافة عمود بقيمة افتراضية ثابتة لا تعيد كتابة الجدول في PG 11+.

### 7.3 تحديث بطاقة المراجعة

تحديث صف واحد لمستخدم واحد — لا حاجة لقفل. تجنّبوا فقط قراءة كل بطاقات المستخدم وكتابتها دفعة واحدة.

---

## 8. الأمان والصلاحيات

هذا القسم يخدم مباشرة الفقرة **3.3 Политика безопасности** في هيكل Логачёв.

1. **ثلاثة أدوار في قاعدة البيانات**، لا مستخدم واحد:
   `app_migrate` (يملك DDL، يُستخدم في الهجرات فقط) · `app_rw` (CRUD على الجداول، بلا DDL) · `app_ro` (قراءة، للتقارير).
   التطبيق يعمل بـ`app_rw`. لا يعمل أبدًا بـsuperuser.
2. **كلمات المرور:** Argon2id أو bcrypt، في التطبيق لا في قاعدة البيانات.
3. **رموز التحديث ورموز الدعوة تُخزَّن مجزّأة** (`token_hash`)، لا نصًا صريحًا — تسرّب نسخة احتياطية لا يعني اختراق الحسابات.
4. **عزل بيانات الطلاب:** الطالب يرى محاولاته فقط، والمدرس يرى مجموعته فقط. التطبيق يفرض هذا. RLS اختيار إضافي — إن استُخدم، اكتبوا الشرط بـ`(SELECT current_setting('app.user_id'))` مرة لا لكل صف، وإلا انهار الأداء.
5. **الحذف الفعلي للمستخدم:** `is_active = false`، لا `DELETE` — وإلا انهار السجل التاريخي كله.
6. لا بيانات شخصية زائدة: لا تخزّنوا جواز السفر ولا رقم الطالب الجامعي بلا حاجة.

---

## 9. الاتصالات والتهيئة

- SQLAlchemy async مع `pool_size=10, max_overflow=5` يكفي تمامًا لمشروع بهذا الحجم. لا تفتحوا اتصالًا لكل طلب.
- إن استُخدم PgBouncer في وضع transaction، أوقفوا الـprepared statements (`prepare_threshold=None` في asyncpg) وإلا ستظهر أخطاء عشوائية.
- `statement_timeout = '10s'` على دور التطبيق: استعلام شارد يُقتَل بدل أن يوقف النظام.

---

## 10. المراقبة — ومادة جاهزة لفصل الاختبار

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

`EXPLAIN (ANALYZE, BUFFERS)` على الاستعلامين المحوريين، قبل الفهارس وبعدها، مع جدول بالأزمنة — هذا **محتوى حقيقي لفقرة «Тестирование»** في الـВКР، وأقوى بكثير من «تم اختبار النظام يدويًا».

---

## 11. الهجرات والنسخ الاحتياطي

- كل migration له `upgrade` و`downgrade` مختبَران محليًا.
- بيانات أولية (المستويات، القواعد، مستخدم إداري) في migration منفصل باسم `seed_*`، لا في نفس migration الجداول.
- `pg_dump` مجدول، مع **اختبار استعادة واحد موثَّق** قبل الدفاع. نسخة احتياطية لم تُختبَر ليست نسخة احتياطية.
- ملف `docker-compose` يُشغّل postgres + minio + api بأمر واحد — هذا جزء من جواب «كيف يُستكمل المشروع بعد الدفاع؟».

---

## 12. تقدير حجم البيانات

| الجدول | الحجم المتوقع في V1 |
|---|---|
| `lexeme` | ~1,200 صفًا (400 مفهوم × 3 لغات) |
| `verb_form` | ~300 (30 فعلًا × 10 صيغ) |
| `sentence` | ~2,000 |
| `attempt_answer` | 50 طالبًا × 30 إجابة/يوم × 90 يومًا ≈ 135,000 |

كل شيء يتسع في الذاكرة بسهولة. لا تقسيم جداول (partitioning) ولا عروض مادية (materialized views) في V1 — تُذكَر في «Перспективы» إن تجاوز `attempt_answer` عشرة ملايين صف.

---

## 13. ما تُرك عمدًا خارج V1

`grammar_tag` منفصل · `user_role` متعدد · `language` كجدول · `course` · تقسيم الجداول · العروض المادية · الحذف الناعم · تتبّع الإصدارات الكامل للمحتوى · RLS.

كلها مذكورة في الفصل التصميمي تحت **Перспективы развития**، مع سبب التأجيل — وهذا بحد ذاته يُقيَّم: اللجنة تقيّم القرارات المرفوضة بقدر ما تقيّم المتخذة.

---

## سجل التغييرات

| # | التغيير | السبب |
|---|---|---|
| 1 | تجميد V1 على 29 جدولًا | — |
| 2 | `attempt_answer.user_id` صار خيارًا مؤجَّلًا بقياس، لا قرارًا | تجنّب ازدواج مصدر الحقيقة بلا مكسب مقيس |
| 3 | `search_form`: `ё→е` فقط (حُذف `й→и`) | `й` و`и` حرفان مختلفان |
| 4 | `attempt.status` + `attempt_answer.client_token` | تعديل الإجابة قبل التسليم، وتغطية التدريب الحر |
| 5 | `lesson_item.options` jsonb | العقد يعد بـ`tenses_in_lesson` ولم يكن للمخطط مصدر لها |
| 6 | `app_user` → `user_account` | اتساق مع `study_group`، وتجنّب الكلمة المحجوزة |
| 7 | التدريب الحر: لا `UNIQUE(attempt_id, exercise_id)` | التكرار في التدريب سلوك مشروع؛ الهوية المنطقية `item_instance_id` يصدرها الخادم |
| 8 | الهجرة `002`: `search_norm` لثلاث لغات، `lexeme.position`، `sentence.marked_text`، `user_account.fallback_lang`، `native_lang` نصّ حرّ | واجهة بثلاث لغات؛ العقد يعد بترتيب المعاني؛ تمييز الجزء المتغيّر؛ إحصاء لغات الطلاب |
| 9 | قيود جديدة: النبر، مفاتيح اللغة في jsonb، `explain_lang <> target_lang` للطلاب | أخطاء بيانات كانت تفشل بصمت |
| 10 | حذف ستة فهارس مكرّرة واستبدال سابع | كلها بادئة لقيد UNIQUE |
| 11 | الهجرة `003_images`: جدولان جديدان `media_asset` و`image_spot` (31 جدولًا)؛ `concept.image_key` ← `image_id`؛ `level.map_image_id`، `topic.plan_image_id`، `lesson.cover_image_id`؛ صورة سطر الحوار ونقطة المتكلّم؛ `lesson_item` النوع `scene`؛ `exercise` النوع `locate` و`image_id` (القرارات Д-43…Д-47) | تصميم «Параллель» يبني التعلّم على الصور؛ لا مكان للوصف البديل والرخصة والنقاط في الـ29 جدولًا. القص مؤجَّل |
