# تقرير الاختبار — الجزء S1 — 2026-11-07

الفرع `shared/S-005-baseline-003`. البيئة: Windows 11، Python 3.12.13، PostgreSQL 16.15 في Docker على المنفذ 55432، وقاعدة `lingualife_test`.

## النتيجة

`pytest -q`: **416 passed، 4 xfailed، 0 failed، 0 skipped**، في 2:55 دقيقة. الإجمالي 420 = 376 الأصلية + 17 لحارس R1 + 27 للتكامل.

| الملف | الطبقة | العدد | يحتاج قاعدة |
|---|---|---:|---|
| `tests/test_metadata_audit.py` | 1 | 219 | لا |
| `tests/test_ddl_compilation.py` | 2 | 66 | لا |
| `tests/test_decision_refs.py` | مراجع القرارات | 2 | لا |
| `tests/test_db_safety.py` | حارس R1 | 17 | لا |
| `tests/test_migration_roundtrip.py` | 3 | 45 | نعم |
| `tests/test_migration_003.py` | 3 | 35 | نعم |
| `tests/content/test_lesson_item_constraints.py` | 3 | 9 | نعم |
| `tests/integration/test_subsystems.py` | التكامل | 23 + 4 xfail | نعم |

## فجوات مفتوحة (xfail ليس نجاحًا)

| الرمز | الفجوة | ما يغلقها | المالك |
|---|---|---|---|
| F1 | `lesson_progress` لا يحفظ رقم نسخة الدرس | هجرة 004 أو تعديل المستندات | أحمد |
| F3 | `quiz_question.kind` بلا CHECK، فتُقبل `'locat'` | هجرة 004 | أحمد |
| G1 | لا خدمة ترفض بطاقة على كلمة غير روسية | خدمة البطاقات | أحمد |
| G2 | تبديل موضعين بـ`UPDATE` واحد يفشل | إزاحة بخطوتين في الخدمة | أحمد |

## RAN

- الطبقتان بلا قاعدة، مع غياب `DATABASE_URL` و`TEST_DATABASE_URL`: 287 passed.
- `pytest -q` الكامل مع غياب `DATABASE_URL`.
- `pytest -q` مع غياب `TEST_DATABASE_URL`: توقف عند الجمع بأربعة أخطاء `UnsafeTestDatabase`، وهذا هو السلوك المطلوب.
- `alembic heads`: رأس واحد `003_images`.
- `alembic upgrade head` على قاعدة التطبيق `lingualife`، دون downgrade.

## FAILED

- سحب صورة MinIO: `minio/minio` رُفض بـ`pull access denied`، و`quay.io/minio/minio` رُفض بـ401. لا تأثير على S1. يلزم حله قبل رفع الملفات.

## NOT RUN

- GitHub Actions: لم يُرفع الفرع بعد، فملف `quality.yml` لم يُجرَّب على الخادم.
- سيناريوهات Playwright الأربعون على الواجهة: مؤجلة إلى أجزاء الواجهة.
- HTTP API: لا يوجد بعد.
- اختبار الاستعادة من نسخة احتياطية.

## حالة ملاحظات المراجعة

| الرمز | الحالة |
|---|---|
| R1 | مغلق |
| R2 | مؤجل إلى تنفيذ endpoint الدرس (عقد v1 + v2) |
| R3 | مؤجل إلى خدمة التصحيح (صيغة `locate`). اختبار التكامل يستخدم `{"spot": N}` |
| R4 | مغلق محليًا، وينتظر أول تشغيل على GitHub |
| R5 | مغلق |
| R6 | مغلق كسياسة، والاستعادة لم تُجرَّب |
| R7 | جزئي: العقد صُحّح. نص الخطأ عن `image_key` داخل الهجرة 003، ولم يُعدَّل لأن القاعدة تمنع المساس بها |
| R8 | مغلق (الروسية) |
| R9 | مغلق وفق Д-48 |
