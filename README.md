# بوت تنبيهات الصفقات (MEXC → تيليجرام)

1. في تيليجرام افتح @BotFather ← /newbot ← انسخ التوكن.
2. افتح بوتك الجديد وأرسل له أي رسالة، ثم افتح في المتصفح:
   https://api.telegram.org/bot<التوكن>/getUpdates
   وانسخ الرقم الذي بعد "chat":{"id": ... (هذا هو CHAT_ID).
3. أنشئ مستودعاً (Repository) على GitHub، وارفع محتوى هذا المجلد كما هو (بما فيه .github).
4. من Settings ← Secrets and variables ← Actions أضف سرّين:
   TELEGRAM_TOKEN و TELEGRAM_CHAT_ID.
5. من تبويب Actions ← scan ← Run workflow ← اكتب test = 1 للتأكد أن الرسالة تصل.
6. عدّل العملات ورأس المال في scan.yml. سيعمل البوت بعدها تلقائياً كل 4 ساعات.
