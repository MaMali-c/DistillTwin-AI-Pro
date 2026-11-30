# DistillTwin AI Pro — راهنمای فارسی

شبیه‌ساز آموزشی و پژوهشی تقطیر پیوسته بنزن–تولوئن، شامل حل پایا، دینامیک، کنترل و بهینه‌سازی.

![نمای واقعی برنامه](docs/media/dashboard.jpg)

## اجرا روی macOS

```bash
git clone https://github.com/MaMali-c/DistillTwin-AI-Pro.git
cd DistillTwin-AI-Pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[solver,api,dev,reports]"
bash scripts/run_local.sh
```

برنامه: http://127.0.0.1:8003/ — ترمینال باید باز بماند.

۱. شرایط عملیاتی را ذخیره و Solve steady state را اجرا کنید.
۲. برای دینامیک، Initialize from steady state و سپس Start را بزنید.
۳. برای تغییر کنترلر ابتدا Pause کنید؛ در Process Control تنظیم و فعال‌سازی را انجام دهید.
۴. مقایسه کنترلرها را از Comparison Studio اجرا کنید تا شرایط اولیه یکسان باشد.
۵. بهینه‌سازی از حلگر فیزیکی استفاده می‌کند؛ پیش‌بینی آماری به‌تنهایی نتیجه تأییدشده نیست.
۶. پیش از بستن سرور خروجی‌ها را ذخیره کنید؛ جلسات فعال با restart از بین می‌روند.

## دامنه علمی

۲۰ سینی تعادلی، کندانسور کامل، مخزن رفلاکس و ریبویلر کتری. مدل رائولت ایده‌آل و دینامیک فشارثابت با هیدرولیک فرضی. نمایش سه‌بعدی شماتیک است و CFD نیست.

آزمون عددی با اعتبارسنجی تجربی تفاوت دارد. داده واقعی HYSYS و آزمایشگاهی ستون هنوز وارد نشده است. ادعای برتری نسبت به شبیه‌ساز صنعتی نداریم.

[معرفی کامل و امکانات](README.md) · [گزارش آخرین تغییرات](docs/WORKFLOW_COMPLETION_FA.md) · [راهنمای ارائه](docs/DEMO_GUIDE.md) · [محدودیت‌ها و مسیر توسعه](docs/ROADMAP.md)
