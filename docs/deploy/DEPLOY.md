# نشر «Понятно» على خدمات مجانية

نسخة عرض للمشرف، لا نسخة تشغيل للجامعة. كل الخدمات أدناه لها خطة مجانية.

الفرع المنشور: `deploy/demo`. فيه الدروس الـ34 مع الصور والتسجيلات الصوتية، وحسابات العرض الستة.

| الجزء | الخدمة | الملف |
|---|---|---|
| الواجهة (React/Vite) | Netlify | `netlify.toml` |
| الـAPI (FastAPI) | Render، الخطة المجانية | `render.yaml` |
| قاعدة البيانات (PostgreSQL) | Supabase | — |
| الصور والتسجيلات | يخدمها الـAPI من `server/content/media` | — |

المتصفح يكلّم Netlify وحده: Netlify يمرّر `/api/*` و`/media/*` إلى Render، كما يفعل بروكسي Vite محليًا. لذلك لا يحتاج الكود أي تعديل، ولا عنوان API مكتوبًا في الواجهة.

## حدود الخطط المجانية

- **Render:** ينام الخادم بعد 15 دقيقة بلا طلبات، وأول طلب بعدها ينتظر نحو دقيقة. افتح الموقع قبل العرض بدقيقتين.
- **Supabase:** قاعدة 500 MB، وتتوقّف المشاريع المجانية بعد أسبوع بلا نشاط؛ تُستأنف من لوحة Supabase.
- **Netlify:** 100 GB نقل شهريًا و300 دقيقة بناء؛ أكثر من كافٍ للعرض.

## 1. Supabase: قاعدة البيانات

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

## 2. Render: الـAPI

1. ادخل Render بحساب GitHub، ثم *New → Blueprint*، واختر المستودع والفرع `deploy/demo`.
2. Render يقرأ `render.yaml` ويطلب قيمتين:
   - `DATABASE_URL`: العنوان من الخطوة 1.4.
   - `CORS_ORIGINS`: عنوان Netlify (مثلًا `https://ponyatno.netlify.app`). يمكن تركه مؤقتًا ثم تعديله بعد الخطوة 3.
   - `DEMO_PASSWORD` (اختياري): كلمة مرور حسابات العرض الستة (`admin@demo.test` و`olga@` و`amal@` و`moussa@` و`layla@` و`reviewer@`)، ثماني أحرف على الأقل. إن تُرك فارغًا تُحمَّل الدروس وحدها.
   - `JWT_SECRET` يولّده Render وحده.
3. بعد التشغيل افتح `https://ponyatno-api.onrender.com/ready`، والجواب المتوقّع `{"status":"ready"}`.
   إن أعطى Render اسمًا آخر للخدمة، فعدّل العنوانين في `netlify.toml`.

عند كل تشغيل: `alembic upgrade head`، ثم `python -m server.demo` إن وُجدت `DEMO_PASSWORD` وإلا `python -m server.content.seed`، ثم `uvicorn`. تحميل الدروس لا يكرّر شيئًا موجودًا. أما `server.demo` فيعيد حسابات العرض الستة إلى حالتها الأولى عند كل تشغيل، ومنها كل استيقاظ للخادم بعد نومه؛ حسابات الطلاب المسجّلين لا تتأثر.

## 3. Netlify: الواجهة

1. *Add new site → Import an existing project*، واختر المستودع والفرع `deploy/demo`.
2. الإعدادات تُقرأ من `netlify.toml` (المجلد `web`، الأمر `npm run build`، الناتج `dist`)، فلا تغيّر شيئًا.
3. بعد النشر، ضع عنوان الموقع في `CORS_ORIGINS` على Render.

## 4. التحقق

- `https://<site>.netlify.app/api/v1/...` يعيد بيانات (لا صفحة HTML).
- صفحة درس تفتح مباشرة من الرابط وبعد التحديث (قاعدة `/* → /index.html`).
- الصور تظهر (`/media/img_<id>`).
- القاعدة الجديدة بلا حسابات طلاب: يسجّل الطالب نفسه من صفحة التسجيل (`POST /api/v1/auth/register`).

## الوسائط حين تكبر

الصور والتسجيلات الآن نحو 17 MB، ويخدمها الـAPI من المستودع، وهذا يكفي للعرض. حين تكبر الوسائط فالخيار المجاني الأقرب هو **Supabase Storage** (1 GB مجانًا) عبر واجهته المتوافقة مع S3: تُملأ `S3_ENDPOINT` و`S3_BUCKET` و`S3_ACCESS_KEY` و`S3_SECRET_KEY` على Render، ويعطي `MediaUrls` روابط موقّعة. هذا لم يُجرَّب بعد مع Supabase، ويحتاج اختبارًا قبل اعتماده.

## ما لا يدخل المستودع

عنوان القاعدة وكلمة مرورها و`JWT_SECRET` تُكتب في لوحتي Render وNetlify فقط، لا في ملف داخل المستودع.
