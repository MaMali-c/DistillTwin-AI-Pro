# اجرای فاز ۷ روی macOS

در پوشه استخراج‌شده `distilltwin-phase1`، با Python3.11+ و Node20+:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,api,solver,reports]'
python -m pytest tests -q
cd frontend
npx pnpm@10 install --frozen-lockfile
npx pnpm@10 test
npx pnpm@10 build
cd ..
python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8003
```

ترمینال باز بماند. آدرس http://127.0.0.1:8003 را باز کن و از منو
Validation & Diagnostics وارد Validation & Benchmark Center شو.
دکمه Run numerical verification آزمون واقعی را آغاز می‌کند. نتایج بعد از پایان
محاسبه ظاهر می‌شوند. برای فعال‌کردن مقایسه کنترلرها، گزینه مربوط را انتخاب کن.
برای بازتولید کاهش انرژی قبلی، Re-solve reported optimum را بزن.

اگر نسخه ساخته‌شده همراه بسته را استفاده می‌کنی، نصب Node و ساخت frontend برای
اجرای محلی ضروری نیست؛ نصب backend و فرمان uvicorn کافی است. این آدرس عمومی نیست.

در ترمینال دوم، از همان پوشه و با محیط مجازی فعال:

```sh
python scripts/validation_studies.py
python scripts/validation_algorithms.py
python scripts/reliability_studies.py
```

خروجی اعتبارسنجی در `reports/validation/` و دو مطالعه جدید در `reports/reliability/` ذخیره می‌شود. مطالعه الگوریتم‌ها ممکن است چند دقیقه
طول بکشد. برای تغییر بودجه/seed/شرایط از schemaهای مستند یا API استفاده کن.
فایل CSV مرجع باید با قالب خالی ارائه‌شده پر شود؛ داده ساختگی را به نام HYSYS وارد نکن.
JSON خروجی شامل تنظیمات، فرضیات و شواهد است. جلسه‌های دینامیکی موقت‌اند؛ آخرین ۵۰ مطالعه پایان‌یافته اعتبارسنجی در `var/validation.sqlite3` نگهداری می‌شوند و با restart باقی می‌مانند. مسیر را می‌توان با `DISTILLTWIN_STUDY_DB` تنظیم کرد. برای نسخه قابل انتقال، خروجی JSON را نگه دارید. دکمه Refresh saved studies مطالعات ذخیره‌شده را نمایش می‌دهد؛ Rerun saved configuration همان تنظیمات را دوباره اجرا می‌کند.

در بخش Uncertainty propagation، دامنه‌ها و نوع توزیع را انتخاب و دلیل فرض‌ها و استقلال را وارد کنید. داده پیش‌فرض صرفاً پیشنهاد نمایشی است. برای بررسی اختلاف مدل از Run fixed-predictor mismatch استفاده کنید؛ این آزمون ۵، ۱۰ و ۲۰ ثانیه زمان هیدرولیکی را با پیش‌بینی ثابت ۱۰ ثانیه مقایسه می‌کند. گزارش PDF انگلیسی است؛ تنظیمات متنی غیرلاتین در آن به شکل Unicode escape حفظ می‌شوند و متن اصلی در JSON/Excel قابل خواندن است.
