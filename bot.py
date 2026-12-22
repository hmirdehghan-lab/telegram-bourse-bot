import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import pytse_client as tse
from datetime import datetime

# ================== تنظیمات ==================
BOT_TOKEN = "توکن_ربات_خودت_رو_اینجا_بذار"   # ← توکن BotFather رو اینجا بذار
# ============================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

def format_number(num):
    """عدد رو با جداکننده هزارگان نشون بده"""
    if num is None:
        return "—"
    try:
        return f"{int(num):,}"
    except:
        return str(num)

def get_stock_info(symbol: str) -> str:
    try:
        ticker = tse.Ticker(symbol.strip())
        
        # اطلاعات لحظه‌ای
        try:
            real = ticker.get_ticker_real_time_info_response()
        except:
            real = None

        # اطلاعات پایه
        title = ticker.title if hasattr(ticker, "title") else symbol
        last_price = getattr(ticker, "last_price", None)
        closing_price = getattr(ticker, "closing_price", None)
        yesterday = getattr(ticker, "yesterday_price", None)
        
        # تغییر قیمت
        change = None
        change_percent = None
        if last_price and yesterday:
            change = last_price - yesterday
            change_percent = (change / yesterday) * 100

        # حجم و ارزش
        volume = getattr(ticker, "volume", None)
        value = getattr(ticker, "value", None)
        count = getattr(ticker, "count", None)

        # بنیادی
        eps = getattr(ticker, "eps", None)
        pe = getattr(ticker, "p_e_ratio", None)
        group_pe = getattr(ticker, "group_p_e_ratio", None)

        # ساخت پیام
        msg = f"📊 **گزارش نماد {symbol}**\n"
        msg += f"نام: {title}\n"
        msg += "────────────────────\n"
        
        if last_price:
            msg += f"آخرین قیمت: `{format_number(last_price)}`\n"
        if closing_price:
            msg += f"قیمت پایانی: `{format_number(closing_price)}`\n"
        if yesterday:
            msg += f"قیمت دیروز: `{format_number(yesterday)}`\n"
            
        if change is not None:
            emoji = "🟢" if change >= 0 else "🔴"
            msg += f"{emoji} تغییر: `{format_number(change)}` ({change_percent:.2f}%)\n"
        
        msg += "────────────────────\n"
        msg += f"حجم معاملات: `{format_number(volume)}`\n"
        msg += f"ارزش معاملات: `{format_number(value)}`\n"
        msg += f"تعداد معاملات: `{format_number(count)}`\n"
        
        if eps or pe:
            msg += "────────────────────\n"
            if eps:
                msg += f"EPS: `{eps}`\n"
            if pe:
                msg += f"P/E: `{pe}`\n"
            if group_pe:
                msg += f"P/E گروه: `{group_pe}`\n"

        msg += f"\n⏰ {datetime.now().strftime('%Y/%m/%d %H:%M')}"
        return msg

    except Exception as e:
        return f"❌ خطا در دریافت اطلاعات نماد «{symbol}»\n\nممکنه نماد اشتباه باشه یا بازار بسته باشه.\nخطا: {str(e)[:100]}"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "سلام 👋\n"
        "ربات گزارش بورس تهران آماده است.\n\n"
        "📌 دستورات:\n"
        "• فقط نماد رو بفرست → مثلاً `فولاد` یا `وبملت`\n"
        "• `/index` → شاخص کل بورس\n"
        "• `/start` → این پیام\n\n"
        "نمونه نمادهای محبوب:\n"
        "`فولاد` `فملی` `شپنا` `وبملت` `خودرو` `شستا`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def index_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        # شاخص کل
        index = tse.Ticker("شاخص کل")
        last = getattr(index, "last_price", None)
        change = getattr(index, "price_change", None)
        
        msg = "📈 **شاخص کل بورس تهران**\n"
        msg += "────────────────────\n"
        if last:
            msg += f"آخرین مقدار: `{format_number(last)}`\n"
        if change is not None:
            emoji = "🟢" if change >= 0 else "🔴"
            msg += f"{emoji} تغییر: `{format_number(change)}`\n"
        msg += f"\n⏰ {datetime.now().strftime('%Y/%m/%d %H:%M')}"
        await update.message.reply_text(msg, parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ خطا در دریافت شاخص:\n{e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = update.message.text.strip()
    
    # اگر دستور بود رد کن
    if symbol.startswith("/"):
        return
        
    await update.message.reply_text("در حال دریافت اطلاعات... ⏳")
    
    report = get_stock_info(symbol)
    await update.message.reply_text(report, parse_mode="Markdown")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("index", index_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("ربات شروع به کار کرد...")
    app.run_polling()

if __name__ == "__main__":
    main()
