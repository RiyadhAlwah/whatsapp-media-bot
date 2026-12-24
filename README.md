# WhatsApp Media Downloader 🎬

بوت واتساب عربي لتحميل الفيديوهات والصوتيات من المحتوى **العام** على YouTube وTikTok وInstagram وFacebook، باستخدام Python (محرك + FastAPI داخلي) وNode.js (جسر whatsapp-web.js) وyt-dlp وFFmpeg وSQLite. يعمل على Termux وينتقل كما هو إلى VPS Ubuntu 24.04.

## ⚠️ تنبيهات صريحة قبل الاستخدام

- **whatsapp-web.js مكتبة غير رسمية** ولا علاقة لها بواتساب/Meta. استخدامها قد يعرّض الرقم **للحظر**، خاصة مع الإرسال الجماعي أو النشاط الآلي المكثف. استخدم رقمًا مخصصًا للبوت لا رقمك الأساسي إن أمكن، وعلى مسؤوليتك.
- الربط يتم بـ **Pairing Code** عبر `client.requestPairingCode(phone)` الحقيقية في المكتبة، ولا يُعرض QR Code إطلاقًا. داخليًا تستدعي المكتبة حدث `qr` لبدء جلسة الربط، لكن الكود يطلب كود الاقتران ويطبعه فقط.
- **Chromium على Termux**: حزمة `chromium` في Termux قد لا تعمل على بعض الأجهزة/الإصدارات. البديل الموثّق: تشغيل الجسر على VPS Ubuntu ونقل مجلد `sessions/`، أو استخدام متصفح متوافق وضبط `CHROMIUM_PATH` في `.env`. سكربت التثبيت يضبط المسار تلقائيًا إن وجد Chromium.
- **حدود واتساب**: إرسال الوسائط له حدود حجم (تقريبًا 64MB للفيديو في كثير من الحالات، وتختلف حسب النوع والمنصة). الحد الافتراضي هنا 64MB وقابل للتغيير من المشرف، والملفات الأكبر تُرفض برسالة واضحة.
- يدعم المحتوى العام فقط؛ لا يتجاوز أنظمة حماية المنصات ولا المحتوى الخاص، واحترم حقوق النشر وشروط كل منصة.
- لا تشارك ملف `.env` ولا مجلد `sessions/` مع أحد؛ من يملكهما يملك جلسة واتساب.

## المميزات

- كشف تلقائي للمنصة من الرابط + قائمة نطاقات مسموحة فقط.
- عرض العنوان والمدة والحجم المتوقع قبل التحميل، ثم إرسال MP4 أو MP3 (`/mp3`).
- طابور تحميل بعدد عمال قابل للضبط، طلب واحد متزامن لكل مستخدم، حد يومي ومهلة بين الطلبات.
- SQLite: مستخدمون، أول/آخر استخدام، تحميلات، فشل، حظر، إجمالي الحجم، سجل عمليات، إعدادات.
- لوحة مشرف بأوامر واتساب (لرقم `ADMIN_PHONE` فقط): إحصائيات، منصات، سجل، حظر/إلغاء، بث جماعي، تغيير حد الحجم، إيقاف/تشغيل الاستقبال.
- رسائل أخطاء عربية، تنظيف تلقائي للملفات المؤقتة، سجلات في `logs/`، واجهات داخلية على `127.0.0.1` فقط محمية برمز محلي.

## التثبيت على Termux

```bash
pkg install -y git unzip
# فك ضغط المشروع ثم:
cd whatsapp-media-bot
bash scripts/install_termux.sh
nano .env   # ADMIN_PHONE وWHATSAPP_PHONE وINTERNAL_TOKEN
bash scripts/start.sh
```

عند أول تشغيل يظهر **Pairing Code** في الشاشة: افتح واتساب > الأجهزة المرتبطة > الربط باستخدام رقم الهاتف > أدخل الكود. الجلسة تُحفظ في `sessions/` وتُستعاد بعد إعادة التشغيل.

## التثبيت على VPS Ubuntu 24.04

```bash
cd whatsapp-media-bot
bash scripts/install_ubuntu.sh
nano .env
bash scripts/start.sh
```

للتشغيل الدائم بـ systemd: عدّل `scripts/whatsapp-media-bot.service` (المسار والمستخدم)، انسخه إلى `/etc/systemd/system/`، ثم `sudo systemctl enable --now whatsapp-media-bot`. ملاحظة: أول ربط يحتاج مشاهدة Pairing Code في السجل (`journalctl -u whatsapp-media-bot -f`).

## الأوامر

للمستخدم: `/start` `/help` `/mp3 [رابط]` `/status` — أو أرسل الرابط مباشرة.
للمشرف: `/admin` يعرض كل أوامر الإدارة.

## الإدارة والتشغيل

```bash
bash scripts/status.sh
bash scripts/stop.sh
bash scripts/restart.sh
bash scripts/logout.sh   # تسجيل الخروج وحذف الجلسة
```

## هيكل المشروع

```
app.py            محرك FastAPI الداخلي
bridge.js         جسر واتساب (Pairing Code)
config.py database.py downloader.py whatsapp.py admin.py queue_manager.py utils.py
handlers/         start.py messages.py downloads.py admin_handlers.py
scripts/          install_termux.sh install_ubuntu.sh start/stop/restart/status/logout + systemd
downloads/ temp/ sessions/ logs/ database/
tests/            اختبارات وحدة
```

محرك التحميل (`downloader.py`) مستقل عن طبقة واتساب، فيمكن استبدال مكتبة الربط مستقبلًا دون تغييره.

## الاختبار

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m py_compile app.py config.py database.py downloader.py whatsapp.py admin.py queue_manager.py utils.py handlers/*.py
node --check bridge.js
```

## الإعدادات (.env)

انظر `.env.example`: رقم المشرف، رقم الربط، حد الحجم، الحد اليومي، المهلة، التوازي، المنافذ، الرمز الداخلي، مسار قاعدة البيانات، `CHROMIUM_PATH`. لا توجد أسرار داخل الكود.
