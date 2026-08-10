# أسواق المصطفى — مرجع النظام على اللابتوب

هذا المجلد هو **أرشيف المشروع** على جهازك:

`C:\Users\win 11\Projects\aswaq-almustafa`

فيه الكود، الشرح، البوت، وملفات البناء. استخدمه مرجعاً إذا ظهر خطأ بعد أشهر أو أردت بناء نسخة جديدة.

---

## 1) هيكلية المشروع

```
aswaq-almustafa/
├── run.py                 تشغيل التطبيق (نافذة سطح مكتب + خادم Waitress)
├── START.bat              تشغيل سريع للتطوير
├── build.spec             إعداد بناء ملف exe
├── requirements.txt       مكتبات بايثون
├── README.md              هذا الملف
├── app/
│   ├── config.py          المسارات والإصدار واسم المتجر
│   ├── database.py        اتصال SQLite وتهيئة الجداول
│   ├── __init__.py        إنشاء تطبيق Flask
│   ├── routes/            الصفحات وواجهات API
│   ├── services/          منطق البيع، النسخ، التحديث، التصفير…
│   ├── templates/         واجهة HTML عربية
│   └── static/            CSS / JS
├── telegram_bot/          بوت تقارير تيليجرام (قراءة فقط)
├── data/                  قاعدة بيانات التطوير: supermarket_data.db
├── backups/               نسخ احتياطية (تطوير)
├── releases/              نسخ exe جاهزة + version.json
└── venv/                  بيئة بايثون المحلية
```

---

## 2) أين قاعدة البيانات؟

الاتصال معرّف في:

- `app/config.py` → المتغير `DB_PATH`
- `app/database.py` → `get_connection()` و `get_db()`

| الوضع | المسار |
|--------|--------|
| تطوير على اللابتوب | `aswaq-almustafa\data\supermarket_data.db` |
| جهاز الكاشير (ملف exe) | مجلد `data\` **بجانب** ملف `AswaqAlMustafa.exe` |

اسم الملف دائماً: `supermarket_data.db`

**مهم عند التحديث:** استبدل الـ `.exe` فقط، واترك مجلد `data\` و `backups\` كما هما بجانب البرنامج.  
لا تشغّل exe جديداً من مجلد فارغ — سيُنشئ قاعدة فارغة ويبدو أن المنتجات اختفت.

سجل التشغيل عند النسخة التنفيذية: `data\logs\app.log` (بجانب الـ exe).

---

## 3) كيفية التشغيل (تطوير)

```powershell
cd "C:\Users\win 11\Projects\aswaq-almustafa"
.\venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

أو انقر نقراً مزدوجاً على `START.bat`.

- محلي: `http://127.0.0.1:5000`
- شبكة (موبايل بنفس الواي فاي): `http://[IP-الجهاز]:5000`
- دخول افتراضي: `admin` / `admin123`

---

## 4) بناء النسخة التنفيذية (خطوة بخطوة)

```powershell
cd "C:\Users\win 11\Projects\aswaq-almustafa"
.\venv\Scripts\activate
pip install -r requirements.txt
pip install pyinstaller
pyinstaller build.spec
```

الناتج: `dist\AswaqAlMustafa.exe`

ثم انسخه إلى مجلد الكاشير (نفس المجلد الذي فيه `data\`) واستبدل الـ exe القديم بعد إغلاق البرنامج تماماً.

---

## 5) بوت تيليجرام

المجلد: `telegram_bot\`

- يقرأ نفس قاعدة البيانات (قراءة فقط).
- عدّل `config.json` (من `config.example.json`) وضع التوكن ومسار الـ DB.
- على جهاز الكاشير: ضع مسار مثل  
  `E:\الكاشير\data\supermarket_data.db`  
  داخل `db_path`.
- شغّله من جهاز واحد فقط: `START_BOT.bat`.

---

## 6) النسخ الاحتياطي

من البرنامج: **الإعدادات → نسخ احتياطي**

الملفات في مجلد `backups\` بجانب البرنامج (أو بجانب المشروع في التطوير).

انصح بنسخ `backups` دورياً إلى فلاشة.

---

## 7) إذا قال صاحب المحل: البرنامج توقف

1. افتح `data\logs\app.log` بجانب الـ exe على جهاز الكاشير.
2. انسخ آخر أسطر الخطأ.
3. افتح مشروع اللابتوب هذا في Cursor والصق الخطأ مع وصف ما كان يفعله الكاشير.

---

## 8) الإصدار الحالي في الكود

- الإصدار: **1.1.0**
- البناء: **20260808b**
