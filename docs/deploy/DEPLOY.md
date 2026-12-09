# نشر «Понятно» على خدمات مجانية

نسخة عرض للمشرف، لا نسخة تشغيل للجامعة. كل الخدمات أدناه لها خطة مجانية.

الفرع المنشور: `main`. فيه الدروس الـ34 مع الصور والتسجيلات الصوتية، وحسابات العرض الستة. كان الموقع يُنشر قبل ذلك من `deploy/demo`، وكل ما فيه دخل `main`، فبقي الفرع القديم للرجوع إليه فقط.

النشر تلقائي (*Auto-Deploy: On Commit*): كل دمج في `main` ينشر الموقع بعد دقيقة أو اثنتين. فلا يُدمج في `main` إلا ما نجح فحصه. ولإيقاف النشر قبل العرض مثلًا: *Settings → Auto-Deploy → Off*، ثم النشر يدويًا من *Manual Deploy*.

| الجزء | الخدمة | الملف |
|---|---|---|
| الواجهة (React/Vite) والـAPI (FastAPI) معًا | Render، خدمة مجانية واحدة | `render.yaml` و`Dockerfile.render` |
| قاعدة البيانات (PostgreSQL) | Render Postgres المجانية (يربطها `render.yaml` تلقائيًا)، أو Supabase بإدخال `DATABASE_URL` يدويًا | — |
| الصور والتسجيلات | يخدمها الـAPI من `server/content/media` | — |

صورة Docker واحدة تبني الواجهة (`web/dist`) ثم تشغّل الـAPI، والـAPI يقدّم الواجهة أيضًا (`server/web.py`، يفعّله المتغيّر `WEB_DIST` المضبوط داخل الصورة). فالموقع كله عنوان واحد: لا CORS ولا بروكسي، ولا عنوان API مكتوب في الواجهة. محليًا لا يتغيّر شيء: Vite يقدّم الواجهة ويمرّر `/api` كما كان.

## حدود الخطط المجانية

- **Render Postgres:** 1 GB، وتنتهي القاعدة المجانية بعد 30 يومًا من إنشائها. للعرض والتقرير يكفي؛ بعدها تُنشأ قاعدة جديدة وتُحمَّل الدروس تلقائيًا عند التشغيل.

- **Render:** ينام الخادم بعد 15 دقيقة بلا طلبات، وأول طلب بعدها ينتظر نحو دقيقة. افتح الموقع قبل العرض بدقيقتين.
- **Supabase:** قاعدة 500 MB، وتتوقّف المشاريع المجانية بعد أسبوع بلا نشاط؛ تُستأنف من لوحة Supabase.
- **Render (Docker):** البناء الأول نحو 5–10 دقائق، لأنه يبني الواجهة ويثبّت مكتبات Python.

## 1. Supabase (اختياري): قاعدة البيانات

هذه الخطوة فقط إن استُعملت Supabase بدل قاعدة Render: احذف قسم `databases` من `render.yaml` واجعل `DATABASE_URL` بـ`sync: false`.

1. أنشئ مشروعًا جديدًا (أو استعمل مشروعًا قائمًا فارغًا). المنطقة: Frankfurt (`eu-central-1`)، قريبة من Render فرانكفورت.
2. **أوقف Data API** قبل أي شيء: *Project Settings → Data API → Enable Data API* (أطفئه).
   هذا ضروري: جداول المشروع في المخطّط `public` بلا RLS، فلو بقيت الـData API مفتوحة لاستطاع أي شخص يملك مفتاح `anon` قراءة الجداول، ومنها `user_account` بتجزئات كلمات المرور. التطبيق لا يستعمل الـData API أصلًا، بل يتّصل بالقاعدة مباشرة.
3. خذ عنوان الاتصال من *Connect → Session pooler* (لا *Direct connection*: الاتصال المباشر IPv6 فقط، وRender لا يصل إليه). سيكون بهذا الشكل:
   ```
   postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   ```
4. حوّله إلى صيغة المشروع: أضف `+psycopg` بعد `postgresql`، و`?sslmode=require` في الآخر:
   ```
   postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   استعمل منفذ **5432** (session pooler)، لا 6543 (transaction pooler).

لا حاجة لإنشاء الجداول يدويًا: Render يشغّل `alembic upgrade head` عند كل تشغيل، وهي تنشئ الجداول الـ31 وامتداد `pg_trgm`.

## 2. Render: الموقع كله

1. ادخل Render بحساب GitHub، ثم *New → Blueprint*، واختر المستودع والفرع `main`.
2. Render يقرأ `render.yaml` ويطلب:
   - `DATABASE_URL`: العنوان من الخطوة 1.4.
   - `DEMO_PASSWORD` (اختياري): كلمة مرور حسابات العرض الستة (`admin@demo.test` و`olga@` و`amal@` و`moussa@` و`layla@` و`reviewer@`)، ثماني أحرف على الأقل. إن تُرك فارغًا تُحمَّل الدروس وحدها.
   - `JWT_SECRET` يولّده Render وحده.
3. بعد التشغيل افتح `https://<الاسم>.onrender.com/ready`، والجواب المتوقّع `{"status":"ready"}`. الاسم يظهر في لوحة Render (المقترح `ponyatno`).

عند كل تشغيل: `alembic upgrade head`، ثم `python -m server.demo` إن وُجدت `DEMO_PASSWORD` وإلا `python -m server.content.seed`، ثم `uvicorn`. تحميل الدروس لا يكرّر شيئًا موجودًا. أما `server.demo` فيعيد حسابات العرض الستة إلى حالتها الأولى عند كل تشغيل، ومنها كل استيقاظ للخادم بعد نومه؛ حسابات الطلاب المسجّلين لا تتأثر.

## 3. التحقق

- `https://<الاسم>.onrender.com/` يفتح صفحة الدخول، و`/api/v1/...` يعيد بيانات JSON (لا صفحة HTML).
- صفحة درس تفتح مباشرة من الرابط وبعد التحديث (قاعدة `/* → /index.html`).
- الصور تظهر (`/media/img_<id>`).
- القاعدة الجديدة بلا حسابات طلاب: يسجّل الطالب نفسه من صفحة التسجيل (`POST /api/v1/auth/register`).

## تجربة الصورة محليًا

```
docker build -f Dockerfile.render -t ponyatno-render .
docker run --rm -p 8090:10000 -e PORT=10000 -e DATABASE_URL=... -e JWT_SECRET=... ponyatno-render
```
ثم افتح `http://localhost:8090`. استعمل قاعدة فارغة للتجربة: التشغيل يُنشئ الجداول ويحمّل الدروس.

## الوسائط حين تكبر

الصور والتسجيلات الآن نحو 17 MB، ويخدمها الـAPI من المستودع، وهذا يكفي للعرض. حين تكبر الوسائط فالخيار المجاني الأقرب هو **Supabase Storage** (1 GB مجانًا) عبر واجهته المتوافقة مع S3: تُملأ `S3_ENDPOINT` و`S3_BUCKET` و`S3_ACCESS_KEY` و`S3_SECRET_KEY` على Render، ويعطي `MediaUrls` روابط موقّعة. هذا لم يُجرَّب بعد مع Supabase، ويحتاج اختبارًا قبل اعتماده.

## ما لا يدخل المستودع

عنوان القاعدة وكلمة مرورها و`JWT_SECRET` تُكتب في لوحة Render فقط، لا في ملف داخل المستودع.
