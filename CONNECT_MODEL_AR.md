# إعداد خدمات الموديل لمسؤول التطبيق

التطبيق يستخدم API أولًا، ثم Ollama تلقائيًا عند تعطل الخدمة، دون قوائم مزود أو Sample
mode للمستخدم. مثال الإعداد يستخدم Groq بموديل openai/gpt-oss-20b، والبديل المحلي
qwen3.5:4b-q4_K_M. أسماء الموديلات إعدادات تشغيل، وليست التزامًا بجودة أو حصة مجانية ثابتة.

## الإعداد

انسخ [.streamlit/secrets.toml.example](.streamlit/secrets.toml.example) إلى
`.streamlit/secrets.toml` فقط إن لم يوجد ملف حالي. أضف المفتاح محليًا ولا تشاركه.

| الإعداد | الوظيفة |
| --- | --- |
| API_BASE_URL | نقطة الخدمة المتوافقة مع OpenAI |
| API_MODEL | اسم الموديل الأساسي |
| API_KEY | مفتاح الخدمة الخاص، خارج Git |
| OLLAMA_BASE_URL | عنوان Ollama المتاح من خادم التطبيق |
| OLLAMA_MODEL | الموديل المحلي الاحتياطي |

متغيرات البيئة لها أولوية، وتوجد مساندة لإعدادات LLM_* القديمة المتوافقة. لا تضع
API_KEY فارغًا في مثال جديد مع توقع استخدام مفتاح قديم مخفي؛ راجع إعداداتك المقصودة.
`setup_groq.py` أداة اختيارية لإعداد أول مفتاح، وترفض استبدال ملف موجود.

```powershell
ollama pull qwen3.5:4b-q4_K_M
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504 --browser.gatherUsageStats false
```

أعد تشغيل التطبيق بعد تغيير الأسرار. اختبر بإعلان اصطناعي ومعلومات وافقت على إرسالها
للـAPI. عند الاستضافة لاحقًا، localhost يشير لخادم التطبيق وليس جهاز الزائر.

## سلوك الفشل والتحقق

التبديل يتم في [providers.py](assistant_core/providers.py)، مع فترة تهدئة لمسار API
غير المتاح. إذا فشل المساران تظهر رسالة عامة وتبقى النتائج المقبولة السابقة. فشل
التحقق البنيوي له تصحيح محدود؛ لا تُقبل نتيجة مختلقة لمجرد فشل الخدمة.

اختبارات routing آلية ومتحكم بها ضمن suite. لا تثبت توفر الحصة أو الخدمة باستمرار.
تجربة `check_delivery_cycle.py` تستخدم Ollama فقط ولا تستدعي API. الأداتان
`evaluate_live.py` و`evaluate_rag.py` تجارب تطوير أقدم ذات إعدادات LLM_*؛ ليستا مسار
التطبيق أو أمر اختبار تلقائي شامل. راجع [TESTING.md](docs/TESTING.md) قبل تشغيلهما.

المراجع الرسمية للإعدادات: [Groq models](https://console.groq.com/docs/models)،
[rate limits](https://console.groq.com/docs/rate-limits)، [Ollama](https://ollama.com/).
النتائج والحدود في [EVALUATION.md](EVALUATION.md).
