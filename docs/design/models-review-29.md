# مراجعة القيود قبل `001_initial` — 29 جدولًا

صفحة مراجعة واحدة. تُقرأ مرة، تُصحَّح الملاحظات، ثم تبدأ نماذج SQLAlchemy.

**رموز `ON DELETE`:** `C` = CASCADE · `R` = RESTRICT · `SN` = SET NULL
كل المفاتيح الأساسية `bigint GENERATED ALWAYS AS IDENTITY` إلا ما ذُكر. كل الأوقات `timestamptz`. كل اللغات `lang_code`.

---

## Core (1)

| # | Table | Owner | PK | Foreign Keys + ON DELETE | UNIQUE | CHECK | Vertical Slice |
|---|---|---|---|---|---|---|---|
| 1 | `user_account` | core / أحمد | `id` | — | `lower(email)` | `role ∈ (student, teacher, editor, admin)` · `can_review_content` not null | خطوة 2 — التسجيل والدخول |

---

## Content — Хамад (15)

| # | Table | PK | Foreign Keys + ON DELETE | UNIQUE | CHECK | Vertical Slice |
|---|---|---|---|---|---|---|
| 2 | `level` | `code` text | — | `position` | `code ~ '^[a-z0-9_]+$'` | هيكل المنهج |
| 3 | `topic` | `id` | `level_code`→level **R** | `(level_code, slug)` · `(level_code, position)` | `status ∈ (draft, published)` | هيكل المنهج |
| 4 | `lesson` | `id` | `topic_id`→topic **R** · `author_id`→user_account **R** | `(topic_id, slug)` · `(topic_id, position)` | `status ∈ (draft, review, published)` · `(status='published') = (published_at IS NOT NULL)` · `revision >= 1` | خطوة 4 — الطالب يفتح الدرس |
| 5 | `lesson_item` | `id` | `lesson_id`→lesson **C** · `lexeme_id`→lexeme **R** · `sentence_id`→sentence **R** · `grammar_rule_id`→grammar_rule **R** · `dialogue_id`→dialogue **R** · `exercise_id`→exercise **R** | `(lesson_id, position)` | `num_nonnulls(5 refs) = 1` · **تطابق `item_type` مع المرجع** (§ملاحظة 3) · `position > 0` | خطوة 4 — تسلسل الدرس |
| 6 | `concept` | `id` | `topic_id`→topic **SN** · `level_code`→level **R** | `slug` | — | — |
| 7 | `lexeme` | `id` | `concept_id`→concept **C** | `(concept_id, lang, form)` | `pos ∈ (noun, verb, adj, adv, prep, phrase)` · `gender IS NULL OR pos IN ('noun','adj')` | خطوة 4 — المفردات |
| 8 | `sentence` | `id` | `level_code`→level **R** | **`(group_id, lang)`** (§ملاحظة 2) | `status ∈ (draft, published)` | خطوة 4 — الأمثلة |
| 9 | `lexeme_sentence` | `(lexeme_id, sentence_id)` مركّب | `lexeme_id`→lexeme **C** · `sentence_id`→sentence **C** | PK يمنع التكرار | `role ∈ (example, collocation)` · `position > 0` | خطوة 4 |
| 10 | `verb_profile` | `lexeme_id` (= FK) | `lexeme_id`→lexeme **C** · `aspect_pair_id`→lexeme **SN** | PK | `aspect ∈ (нсв, св)` · `aspect_pair_id <> lexeme_id` | خطوة 4 — الأفعال |
| 11 | `verb_form` | `id` | `verb_lexeme_id`→lexeme **C** | `UNIQUE NULLS NOT DISTINCT (verb_lexeme_id, tense, person, number, gender)` | `tense ∈ (present, past, future)` · `person ∈ (1,2,3)` · `number ∈ (sg,pl)` · **قيد اتساق الزمن** (§ملاحظة 4) | خطوة 5 — تدريب التصريف |
| 12 | `grammar_rule` | `id` | `level_code`→level **R** | **`code`** | `code ~ '^[a-z][a-z0-9_]*$'` | خطوة 7 — تحليل الأخطاء |
| 13 | `dialogue` | `id` | `topic_id`→topic **R** | `slug` | `status ∈ (draft, published)` | الاستماع |
| 14 | `dialogue_line` | `id` | `dialogue_id`→dialogue **C** · `sentence_id`→sentence **R** (§ملاحظة 1) | `(dialogue_id, position)` | `position > 0` | الاستماع |
| 15 | `exercise` | `id` | `grammar_code`→grammar_rule(`code`) **R** · `topic_id`→topic **SN** · `lesson_id`→lesson **SN** | — | `kind ∈ (mcq, fill_blank, match, order, listen, conjugation)` · `answer_mode ∈ (client, server)` · `source ∈ (authored, generated)` | خطوة 5 |
| 16 | `content_review` | `id` | `lesson_id`→lesson **C** · `reviewer_id`→user_account **R** | — | `decision ∈ (approved, rejected)` · `revision >= 1` | سير اعتماد المحتوى |

---

## Learner & Teacher — Ахмед (13)

| # | Table | PK | Foreign Keys + ON DELETE | UNIQUE | CHECK | Vertical Slice |
|---|---|---|---|---|---|---|
| 17 | `study_group` | `id` | `teacher_id`→user_account **R** | `(teacher_id, name)` | `is_active` not null | خطوة 1 — المدرس ينشئ مجموعة |
| 18 | `group_member` | `(study_group_id, user_id)` مركّب | `study_group_id`→study_group **C** · `user_id`→user_account **R** | PK يمنع التكرار | `status ∈ (active, removed)` | خطوة 2 — انضمام الطالب |
| 19 | `group_invite` | `id` | `study_group_id`→study_group **C** · `created_by`→user_account **R** | `token_hash` | `max_uses > 0` · `uses_count <= max_uses` · `uses_count >= 0` · `expires_at > created_at` | خطوة 1، 2 |
| 20 | `learning_list` | `id` | `owner_user_id`→user_account **R** · `study_group_id`→study_group **SN** | — | `kind ∈ (vocab, verb, mixed)` | خطوة 3 — قوائم المدرس / My Words |
| 21 | `list_item` | `(learning_list_id, lexeme_id)` مركّب | `learning_list_id`→learning_list **C** · `lexeme_id`→lexeme **R** | PK يمنع التكرار · `(learning_list_id, position)` | `position > 0` | خطوة 3 |
| 22 | `assignment` | `id` | `study_group_id`→study_group **C** · `teacher_id`→user_account **R** · `lesson_id`→lesson **R** · `learning_list_id`→learning_list **R** · `quiz_id`→quiz **R** | — | `num_nonnulls(lesson_id, learning_list_id, quiz_id) = 1` · `due_at IS NULL OR due_at > created_at` | خطوة 3 |
| 23 | `assignment_user` | `(assignment_id, user_id)` مركّب | `assignment_id`→assignment **C** · `user_id`→user_account **R** | PK يمنع التكرار | `status ∈ (assigned, started, completed)` · `(status='completed') = (completed_at IS NOT NULL)` | خطوة 3 |
| 24 | `attempt` | `id` | `user_id`→user_account **R** · `quiz_id`→quiz **SN** · `lesson_id`→lesson **SN** | — | `kind ∈ (quiz, practice, review)` · `status ∈ (in_progress, submitted, abandoned)` · `completed_at IS NULL OR completed_at >= started_at` · `kind='quiz' → quiz_id IS NOT NULL` | خطوة 6 — الجلسة |
| 25 | `attempt_answer` | `id` | `attempt_id`→attempt **C** · `quiz_question_id`→quiz_question **SN** · `exercise_id`→exercise **SN** · `lexeme_id`→lexeme **SN** · `verb_form_id`→verb_form **SN** | `(attempt_id, client_token)` · **جزئي:** `(attempt_id, quiz_question_id) WHERE quiz_question_id IS NOT NULL` | `question_snapshot IS NOT NULL` · `is_correct` not null | خطوة 6، 7 — تحليل الأخطاء |
| 26 | `lesson_progress` | `(user_id, lesson_id)` مركّب | `user_id`→user_account **R** · `lesson_id`→lesson **C** | PK = صف واحد لكل زوج | `status ∈ (not_started, in_progress, completed)` · `(status='completed') = (completed_at IS NOT NULL)` | خطوة 4 |
| 27 | `review_card` | `id` | `user_id`→user_account **R** · `lexeme_id`→lexeme **C** · `verb_form_id`→verb_form **C** · `grammar_rule_id`→grammar_rule **C** | **3 فهارس جزئية** (§ملاحظة 5) | `num_nonnulls(3 refs) = 1` · **تطابق `card_type` مع المرجع** · `ease BETWEEN 1.30 AND 3.00` · `interval_days >= 0` · `repetitions >= 0` | خطوة 8 — المراجعة الشخصية |
| 28 | `quiz` | `id` | `author_id`→user_account **R** · `study_group_id`→study_group **SN** · `learning_list_id`→learning_list **SN** · `topic_id`→topic **SN** · `grammar_code`→grammar_rule(`code`) **SN** | — | `source ∈ (procedural, ai_draft)` · `status ∈ (draft, approved)` · `question_count BETWEEN 1 AND 50` | خطوة 10 — اختبار المدرس |
| 29 | `quiz_question` | `id` | `quiz_id`→quiz **C** · `exercise_id`→exercise **SN** · `lexeme_id`→lexeme **SN** · `verb_form_id`→verb_form **SN** | `(quiz_id, position)` | `prompt_snapshot IS NOT NULL` · `correct_snapshot IS NOT NULL` · `position > 0` | خطوة 10 |

---

# ست ملاحظات كشفتها المراجعة

## 1. `dialogue_line.sentence_group_id` لا يصلح مفتاحًا أجنبيًا — يجب تغييره

في المخطط كتبنا `dialogue_line.sentence_group_id`. لكن `group_id` **ليس فريدًا** في `sentence` (الغرض منه أن يجمع الترجمات)، فلا يمكن أن يكون هدف FK. النتيجة: مرجع رخو لا تفرضه قاعدة البيانات، وسطر حوار قد يشير إلى مجموعة غير موجودة.

**التصحيح:** `dialogue_line.sentence_id` → `sentence(id)` **RESTRICT** (يشير إلى الجملة بلغة الهدف)، والترجمات تُستخرج بـ`WHERE group_id = (SELECT group_id FROM sentence WHERE id = …)`. تكامل مرجعي حقيقي، ونفس النتيجة في العقد.

## 2. `sentence` يحتاج `UNIQUE(group_id, lang)` — وهو غير موجود

بلا هذا القيد يمكن إدخال ترجمتين عربيتين لنفس الجملة، فتعرض الواجهة إحداهما عشوائيًا. المجموعة الواحدة = جملة واحدة لكل لغة.

## 3. `lesson_item` يحتاج قيدًا ثانيًا: تطابق النوع مع المرجع

`num_nonnulls(...) = 1` يضمن مرجعًا واحدًا، لكنه **لا يمنع** `item_type = 'grammar'` مع `dialogue_id` مملوءًا:

```sql
CHECK (
  (item_type IN ('vocabulary','verb') AND lexeme_id       IS NOT NULL) OR
  (item_type = 'sentence'             AND sentence_id     IS NOT NULL) OR
  (item_type = 'grammar'              AND grammar_rule_id IS NOT NULL) OR
  (item_type = 'dialogue'             AND dialogue_id     IS NOT NULL) OR
  (item_type = 'exercise'             AND exercise_id     IS NOT NULL)
)
```

النوعان `vocabulary` و`verb` يشتركان في `lexeme_id` — وهذا مقصود: الفعل lexeme بـ`pos = 'verb'`.

نفس القيد مطلوب في `review_card` بين `card_type` والمرجع:
`meaning` → `lexeme_id` · `verb_conjugation` → `verb_form_id` · `grammar` → `grammar_rule_id`.

## 4. قيد اتساق `verb_form` — أهم قيد في المخطط

`UNIQUE NULLS NOT DISTINCT` يمنع التكرار، لكنه لا يمنع **صيغة ماضٍ بشخص** أو **مضارعًا بجنس**:

```sql
CHECK (
  (tense IN ('present','future') AND person IS NOT NULL AND gender IS NULL) OR
  (tense = 'past' AND person IS NULL AND
     ((number = 'sg' AND gender IS NOT NULL) OR (number = 'pl' AND gender IS NULL)))
)
```

الماضي الجمع بلا جنس (`говорили`)، والماضي المفرد بجنس (`говорил / говорила / говорило`). هذا القيد وحده سيمسك أكثر خطأ محتمل في سكربت توليد التصريفات.

## 5. `review_card` — ثلاثة فهارس جزئية لا قيد واحد

`UNIQUE(user_id, lexeme_id, card_type)` العادي يفشل بسبب فخ NULL نفسه:

```sql
CREATE UNIQUE INDEX review_card_lexeme_uniq   ON review_card (user_id, lexeme_id, card_type)       WHERE lexeme_id       IS NOT NULL;
CREATE UNIQUE INDEX review_card_verbform_uniq ON review_card (user_id, verb_form_id, card_type)    WHERE verb_form_id    IS NOT NULL;
CREATE UNIQUE INDEX review_card_grammar_uniq  ON review_card (user_id, grammar_rule_id, card_type) WHERE grammar_rule_id IS NOT NULL;
```

## 6. التدريب الحر: ما الذي يمنع التكرار وما الذي لا يمنعه

| الوضع | يُمنع | لا يُمنع |
|---|---|---|
| اختبار | إجابتان لنفس السؤال — `UNIQUE(attempt_id, quiz_question_id)` جزئي | — |
| تدريب حر | إعادة إرسال نفس الطلب — `UNIQUE(attempt_id, client_token)` | **تكرار نفس التمرين** — سلوك مشروع |

**لا تضعوا `UNIQUE(attempt_id, exercise_id)`** — الطالب يتدرب على نفس الفعل ثلاث مرات في الجلسة، وهذا صحيح.

عمود `item_instance_id` uuid nullable يصدره الخادم عند تقديم عنصر تدريب، وهو الهوية المنطقية هناك عند الحاجة لربط الإجابة بالعرض المحدد.

---

# فهارس المفاتيح الأجنبية

PostgreSQL لا ينشئها. ما لم يغطّه مفتاح أساسي أو قيد فريد أعلاه:

```sql
CREATE INDEX ON topic            (level_code);
CREATE INDEX ON lesson           (topic_id, status);
CREATE INDEX ON lesson           (author_id);
CREATE INDEX ON lesson_item      (lexeme_id);
CREATE INDEX ON lesson_item      (exercise_id);
CREATE INDEX ON concept          (topic_id);
CREATE INDEX ON lexeme           (concept_id, lang);
CREATE INDEX ON sentence         (group_id);
CREATE INDEX ON lexeme_sentence  (sentence_id);
CREATE INDEX ON verb_form        (verb_lexeme_id, tense);
CREATE INDEX ON dialogue_line    (sentence_id);
CREATE INDEX ON exercise         (grammar_code);
CREATE INDEX ON exercise         (lesson_id);
CREATE INDEX ON content_review   (lesson_id, created_at DESC);
CREATE INDEX ON study_group      (teacher_id);
CREATE INDEX ON group_member     (user_id);
CREATE INDEX ON group_invite     (study_group_id);
CREATE INDEX ON learning_list    (owner_user_id);
CREATE INDEX ON learning_list    (study_group_id);
CREATE INDEX ON list_item        (lexeme_id);
CREATE INDEX ON assignment       (study_group_id, created_at DESC);
CREATE INDEX ON assignment_user  (user_id, status);
CREATE INDEX ON attempt          (user_id, started_at DESC);
CREATE INDEX ON attempt          (quiz_id);
CREATE INDEX ON attempt_answer   (attempt_id);
CREATE INDEX ON attempt_answer   (grammar_code, answered_at) WHERE NOT is_correct;
CREATE INDEX ON lesson_progress  (user_id, status);
CREATE INDEX ON review_card      (user_id, due_at);
CREATE INDEX ON quiz             (author_id, created_at DESC);
CREATE INDEX ON quiz             (study_group_id);
CREATE INDEX ON quiz_question    (exercise_id);
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX lexeme_search_trgm  ON lexeme USING gin (search_form gin_trgm_ops);
```

---

# فحص الاتساق — إجابات مباشرة

| السؤال | الحالة |
|---|---|
| كل FK له `ON DELETE` مقصود | ✅ — لا اعتماد على الافتراضي في أي صف أعلاه |
| منع التكرار في العلاقات المتعددة | ✅ — `lexeme_sentence`, `group_member`, `list_item`, `assignment_user`, `lesson_progress` كلها بمفتاح أساسي مركّب |
| قاعدة «مرجع واحد بالضبط» | ✅ — `lesson_item`, `assignment`, `review_card` بـ`num_nonnulls = 1`، **وقيد تطابق النوع** (ملاحظتان 3 و5) |
| `verb_form` و NULL في الماضي | ✅ — `UNIQUE NULLS NOT DISTINCT` + قيد الاتساق (ملاحظة 4) |
| تكرار سؤال الاختبار يُمنع، وتكرار التدريب لا يُمنع | ✅ — ملاحظة 6 |
| snapshots تاريخية | ✅ — `quiz_question.prompt/correct_snapshot` و`attempt_answer.question_snapshot` كلها `NOT NULL` |
| `grammar_rule.code` فريد وهو الوسم التحليلي | ✅ — `UNIQUE`، و`exercise.grammar_code` FK إليه، و`attempt_answer.grammar_code` نسخة نصّية حرة (تاريخية) |
| `position` فريد داخل الأب | ✅ — `lesson_item`, `dialogue_line`, `quiz_question`, `list_item`, `topic`, `lesson` |
| صف واحد لكل `(user_id, lesson_id)` | ✅ — مفتاح أساسي مركّب |
| بطاقتا مراجعة متطابقتان مستحيلتان | ✅ — ثلاثة فهارس جزئية |
| أسماء غير محجوزة | ✅ — `study_group`, `user_account`, `position`. **وأيضًا `learning_list` لا `list`** (§أدناه) |
| فهرس لكل FF مستخدم في joins | ✅ — القائمة أعلاه |
| اتساق الأوقات والمنطقيات | ✅ — `_at` لكل وقت، `is_/can_` لكل منطقي، `created_at` في كل جدول قابل للإنشاء |
| مفاتيح التخزين لا تظهر في العقد | ✅ — `image_key/audio_key` في قاعدة البيانات فقط؛ العقد يعيد `{asset_id, url}` |

**ملاحظة تسمية:** استخدمت `learning_list` لا `list`. السبب: `LIST` كلمة مفتاحية في SQL/PLpgSQL وفي عدة أدوات ORM، و`list` اسم نوع مدمج في Python فيلتبس في الكود. `learning_list` يوضح الغرض بلا تكلفة.

---

# ترتيب التنفيذ وفحص الهجرة

```
models (core/base.py أولًا)  →  001_initial  →  upgrade  →  downgrade  →  upgrade  →  seed  →  endpoint
```

**`core/base.py` قبل أي نموذج**، يكتبه واحد منكما ويستورده الاثنان: `Base` · `IdMixin` (bigint identity) · `TimestampMixin` · تعريف `lang_code` · اصطلاح تسمية القيود.

اصطلاح التسمية مهم تحديدًا لأن Alembic بدونه يولّد أسماء قيود عشوائية لا يمكن الرجوع عنها في `downgrade`:

```python
from sqlalchemy import MetaData

metadata = MetaData(naming_convention={
    "ix":  "ix_%(table_name)s_%(column_0_N_name)s",
    "uq":  "uq_%(table_name)s_%(column_0_N_name)s",
    "ck":  "ck_%(table_name)s_%(constraint_name)s",
    "fk":  "fk_%(table_name)s_%(column_0_name)s",
    "pk":  "pk_%(table_name)s",
})
```

**فحص `upgrade → downgrade → upgrade` على قاعدة فارغة قبل أي بيانات.** ثلاثة أشياء تفشل عادة في `downgrade` ويجب التأكد من كتابتها يدويًا:
1. `DROP DOMAIN lang_code` — Alembic لا يولّده تلقائيًا.
2. `DROP EXTENSION pg_trgm` — كذلك.
3. الفهارس الجزئية والفريدة المكتوبة بـ`op.execute()` — تحتاج `DROP INDEX` صريحًا في `downgrade`.

القيود المكتوبة بـSQL خام (`UNIQUE NULLS NOT DISTINCT`، الفهارس الجزئية، العمود المولَّد `search_form`) تُكتب بـ`op.execute(...)` في `upgrade` ويقابلها `op.execute("DROP ...")` في `downgrade`.

بعد نجاح الدورة ثلاث مرات: `seed` صغير (مستوى + موضوع + درس + 5 كلمات + فعل واحد) ثم الـendpoint واختبار العقد.
