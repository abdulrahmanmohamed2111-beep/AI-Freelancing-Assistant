# قاعدة البيانات في نسخة التسليم

المخزن الفعلي للتطبيق الموثق هو PostgreSQL 17 مع pgvector داخل Docker Compose.
الحسابات والبروفايلات والمشاريع والوظائف ونتائج الأيجنتس والمقترحات والفهرس مرتبطة
بمساحة بيانات صاحب الحساب. ملف المخطط في [migrations](migrations/)، وشرح التدفق في
[ARCHITECTURE.md](ARCHITECTURE.md).

## الإعداد والتشغيل

من جذر المستودع، بعد تشغيل Docker Desktop بوضع Linux containers:

```powershell
.\.venv\Scripts\python.exe setup_database.py
.\.venv\Scripts\python.exe check_database.py
```

استخدم مفسر بيئة التطوير الموجود عندك إن لم تكن أنشأت `.venv`؛ خطوات الإنشاء في
[README](README.md). السكربت يشغّل الخدمة ويطبق migrations مرقمة ويحافظ على SQLite
القديمة كنسخة استرجاع. الاستيراد لا يستبدل بروفايلًا موجودًا بالفعل في PostgreSQL.

قاعدة البيانات متاحة على `127.0.0.1:55432`. كلمة المرور وبيانات الاتصال في `.env`
و`data/database.json` المستبعدين من Git. التشغيل اللاحق `docker compose up -d --wait`،
والإيقاف دون حذف البيانات `docker compose stop`. لا تستخدم حذف الـvolume كحل لخطأ اتصال.

## الجداول المستخدمة

| المجموعة | الوظيفة |
| --- | --- |
| accounts, account_sessions, login_attempts | الحسابات والتوكنات وحد محاولات الدخول |
| workspaces | حدود ملكية بيانات كل حساب |
| profiles, profile_versions, projects | البيانات المعتمدة وإصداراتها والمشاريع المراجعة |
| documents, document_chunks, rag_indexes | نصوص الأدلة، المقاطع، المتجهات وإصدار الفهرس |
| jobs, workflow_runs | الوظيفة وسياق التحليل المرتبط بإصدار الوظيفة والبروفايل |
| stage_results | نسخ analysis/retrieval/matching/estimation/proposal/review |
| proposals | النص الفني والشروط المالية وإصدارات المسودة والموافقة |

`application_events` جدول محجوز في المخطط؛ لا يعني وجود واجهة تتبع طلبات تقديم شغالة.
عمود `file_bytes` موجود بالمخطط، لكن مسار رفع CV الحالي لا يحتفظ بالملف الأصلي؛ يحفظ
النص المعتمد والحقول فقط. تم تنفيذ embeddings والاسترجاع فعلًا، وليسا مجرد تجهيز مخطط.

## الملكية والإصدارات

كل حساب له workspace فريد، مع فحوص ملكية واستعلامات مقيدة بـworkspace_id. هذا ليس
ادعاءً باستخدام PostgreSQL RLS أو تدقيق أمني مستقل. تغير البروفايل يجعل فهرسه القديم
غير صالح ويجعل النتائج التابعة قديمة. تغير التقدير يبطل المقترح المرتبط بنسخة سابقة.
الحفظ يرفض الكتابة بإصدار قديم والتعديلات المتزامنة غير المتوافقة.

استعادة الصفحة والمرحلة بعد Reload مبنية على جلسة موثقة ونتائج محفوظة في التطبيق،
وليست تشغيل LangGraph durable checkpointer. لا تُحفظ تعديلات النماذج غير المحفوظة تلقائيًا.

## التحقق

```powershell
.\.venv\Scripts\python.exe check_database.py
.\.venv\Scripts\python.exe check_accounts.py
.\.venv\Scripts\python.exe check_estimation.py
.\.venv\Scripts\python.exe check_reviewer.py
.\.venv\Scripts\python.exe check_rag.py
```

الاختبارات تستخدم معاملات تتراجع عن بياناتها الاصطناعية؛ فحص RAG يستخدم موديل embeddings
الحقيقي. النتائج والتاريخ في [EVALUATION.md](EVALUATION.md)، وحدود الحسابات في
[AUTH_AR.md](AUTH_AR.md). النسخة السابقة من هذا الدليل محفوظة كتاريخ تطوير في
[الأرشيف](docs/archive/README.md)، وليست وصفًا للتنفيذ الحالي.
