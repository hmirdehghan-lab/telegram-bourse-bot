import logging
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from datetime import datetime

# ================== تنظیمات ==================
BOT_TOKEN = "توکن_ربات_خودت_رو_اینجا_بذار"   # ← توکن BotFather
# ============================================

FUNDAI_BASE = "https://fundai.ir/api/v1"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; TelegramBourseBot/1.0)",
    "Accept": "application/json",
}

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

def format_number(num, decimals=0):
    if num is None:
        return "—"
    try:
        if decimals > 0:
            return f"{float(num):,.{decimals}f}"
        return f"{int(float(num)):,}"
    except Exception:
        return str(num)

def format_percent(val):
    if val is None:
        return "—"
    try:
        p = float(val) * 100
        return f"{p:.1f}%"
    except Exception:
        return str(val)

def find_company(symbol: str) -> dict | None:
    """جستجوی نماد در فاندای و برگرداندن slug و نام"""
    try:
        r = requests.get(
            f"{FUNDAI_BASE}/general/companies-list/",
            params={"search": symbol.strip()},
            headers=HEADERS,
            timeout=12,
        )
        r.raise_for_status()
        data = r.json()
        results = data.get("results") or []
        if not results:
            return None
        # اولویت با تطابق دقیق نماد
        for item in results:
            if item.get("symbol", "").strip() == symbol.strip():
                return item
        return results[0]
    except Exception as e:
        logging.error(f"search error: {e}")
        return None

def get_json(url: str) -> dict | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        logging.error(f"GET {url} failed: {e}")
        return None

def build_fundai_report(symbol: str) -> str:
    company = find_company(symbol)
    if not company:
        return (
            f"❌ نماد «{symbol}» در فاندای پیدا نشد.\n"
            "املای فارسی نماد را چک کنید (مثلاً فملی، فولاد، وبملت)."
        )

    slug = company.get("slug") or company.get("eng_name")
    name = company.get("name", symbol)
    fa_symbol = company.get("symbol", symbol)
    industry = company.get("industry", "—")

    market = get_json(f"{FUNDAI_BASE}/market/{slug}/data/") or {}
    ratios = get_json(f"{FUNDAI_BASE}/market/{slug}/ratios/") or {}
    overview = get_json(f"{FUNDAI_BASE}/info/{slug}/overview-mix/") or {}

    company_ratios = (ratios.get("company") or {}) if ratios else {}
    industry_ratios = (ratios.get("industry") or {}) if ratios else {}
    row = (ratios.get("row") or {}) if ratios else {}

    # —— پیام ——
    lines = []
    lines.append(f"📊 **تحلیل بنیادی {fa_symbol}**")
    lines.append(f"{name}")
    lines.append(f"گروه: {industry}")
    lines.append("────────────────────")

    # قیمت و معاملات
    last = market.get("last") or market.get("close")
    close = market.get("close")
    yesterday = market.get("yesterday_price")
    change = None
    change_pct = None
    if last is not None and yesterday:
        try:
            change = float(last) - float(yesterday)
            change_pct = (change / float(yesterday)) * 100
        except Exception:
            pass

    if last is not None:
        lines.append(f"آخرین قیمت: `{format_number(last)}` ریال")
    if close is not None and close != last:
        lines.append(f"قیمت پایانی: `{format_number(close)}` ریال")
    if change is not None:
        emoji = "🟢" if change >= 0 else "🔴"
        lines.append(f"{emoji} تغییر: `{format_number(change)}` ({change_pct:.2f}%)")

    vol = market.get("volume")
    val = market.get("transactions_value")
    if vol is not None:
        lines.append(f"حجم: `{format_number(vol)}`")
    if val is not None:
        lines.append(f"ارزش معاملات: `{format_number(val)}` میلیارد تومان")

    mcap = market.get("market_value")
    if mcap is not None:
        lines.append(f"ارزش بازار: `{format_number(mcap)}` میلیارد تومان")

    real_power = market.get("real_power")
    if real_power is not None:
        lines.append(f"قدرت خریدار حقیقی: `{format_number(real_power, 2)}` برابر")

    lines.append("────────────────────")
    lines.append("**نسبت‌های کلیدی (TTM)**")

    pe = company_ratios.get("pe_ttm") or market.get("pe_ttm") or row.get("pe_ttm")
    ps = company_ratios.get("ps_ttm") or market.get("ps_ttm")
    pb = company_ratios.get("pb")
    roe = company_ratios.get("roe_ttm")
    roa = company_ratios.get("roa_ttm")
    npm = company_ratios.get("net_profit_margin_ttm")
    gpm = company_ratios.get("gross_profit_margin_ttm")

    if pe is not None:
        ind_pe = industry_ratios.get("pe_ttm")
        pe_txt = f"P/E: `{format_number(pe, 2)}`"
        if ind_pe is not None:
            pe_txt += f"  (صنعت: {format_number(ind_pe, 2)})"
        lines.append(pe_txt)
    if ps is not None:
        lines.append(f"P/S: `{format_number(ps, 2)}`")
    if pb is not None:
        lines.append(f"P/B: `{format_number(pb, 2)}`")
    if roe is not None:
        lines.append(f"ROE: `{format_percent(roe)}`")
    if roa is not None:
        lines.append(f"ROA: `{format_percent(roa)}`")
    if npm is not None:
        lines.append(f"حاشیه سود خالص: `{format_percent(npm)}`")
    if gpm is not None:
        lines.append(f"حاشیه سود ناخالص: `{format_percent(gpm)}`")

    eps = row.get("eps")
    if eps is not None:
        lines.append(f"EPS (TTM): `{format_number(eps)}` ریال")

    # خلاصه وضعیت ساده
    lines.append("────────────────────")
    lines.append("**خلاصه تحلیل**")

    summary_parts = []
    if pe is not None and industry_ratios.get("pe_ttm"):
        try:
            if float(pe) < float(industry_ratios["pe_ttm"]):
                summary_parts.append("P/E پایین‌تر از صنعت")
            else:
                summary_parts.append("P/E بالاتر از صنعت")
        except Exception:
            pass
    if npm is not None:
        try:
            if float(npm) >= 0.2:
                summary_parts.append("حاشیه سود خالص قوی")
            elif float(npm) >= 0.1:
                summary_parts.append("حاشیه سود متوسط")
            else:
                summary_parts.append("حاشیه سود ضعیف")
        except Exception:
            pass
    if roe is not None:
        try:
            if float(roe) >= 0.25:
                summary_parts.append("بازده حقوق صاحبان سهام خوب")
        except Exception:
            pass

    if summary_parts:
        lines.append(" • " + " | ".join(summary_parts))
    else:
        lines.append("دادهٔ کافی برای جمع‌بندی خلاصه موجود نبود.")

    # محصولات (اگر باشد)
    products = (overview.get("products") or {}) if overview else {}
    rows = products.get("rows") or []
    if rows:
        lines.append("────────────────────")
        lines.append(f"**ترکیب فروش (گزارش ماهانه تا {products.get('date', '—')})**")
        for i, rowp in enumerate(rows[:5]):
            title = rowp.get("title", "—")
            val = rowp.get("value")
            lines.append(f"• {title}: `{format_number(val)}`")

    lines.append("")
    lines.append(f"منبع: فاندای | {datetime.now().strftime('%Y/%m/%d %H:%M')}")
    lines.append(f"صفحه کامل: https://fundai.ir/company/{slug}")

    return "\n".join(lines)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "سلام 👋\n"
        "ربات تحلیل بنیادی بورس (متصل به **فاندای**)\n\n"
        "📌 فقط نماد رو بفرست:\n"
        "`فملی`  `فولاد`  `وبملت`  `شپنا`  `خودرو`\n\n"
        "خروجی شامل:\n"
        "• قیمت و معاملات\n"
        "• نسبت‌های P/E, P/S, ROE, حاشیه سود و مقایسه با صنعت\n"
        "• خلاصه تحلیل\n"
        "• ترکیب فروش (در صورت موجود بودن)\n\n"
        "دستورات:\n"
        "/start — این راهنما"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = (update.message.text or "").strip()
    if not symbol or symbol.startswith("/"):
        return

    await update.message.reply_text(f"در حال دریافت و تحلیل «{symbol}» از فاندای... ⏳")

    report = build_fundai_report(symbol)
    # پیام‌های خیلی بلند را تکه نکنیم مگر لازم شود
    if len(report) > 4000:
        report = report[:3900] + "\n\n… (کوتاه‌شده)"

    await update.message.reply_text(report, parse_mode="Markdown", disable_web_page_preview=True)


def main():
    if not BOT_TOKEN or "توکن" in BOT_TOKEN:
        raise SystemExit("لطفاً BOT_TOKEN را در فایل bot.py تنظیم کنید.")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("ربات فاندای شروع به کار کرد...")
    app.run_polling()


if __name__ == "__main__":
    main()
