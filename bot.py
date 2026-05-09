import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)

# ─── লগিং সেটআপ ───────────────────────────────────────────────
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─── কনফিগ ────────────────────────────────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_ID   = int(os.environ.get("ADMIN_ID", "123456789"))   # আপনার Telegram User ID

# ─── সার্ভিস মূল্য তালিকা (টাকায়) ────────────────────────────
SERVICES = {
    "gmail": {
        "name": "📧 Gmail Service",
        "items": [
            ("Gmail Account (Fresh)", 30),
            ("Gmail Account (PVA)", 50),
            ("OTP Gmail BUY", 20),
        ]
    },
    "facebook": {
        "name": "👤 Facebook Account",
        "items": [
            ("Facebook Old Account (2018+)", 80),
            ("Facebook Fresh Account", 40),
            ("Facebook PVA Account", 100),
        ]
    },
    "vpn": {
        "name": "🔐 VPN / BPN Service",
        "items": [
            ("VPN 1 Month", 50),
            ("VPN 3 Month", 120),
            ("BPN Premium", 80),
        ]
    },
    "mobile": {
        "name": "📱 Mobile Numbers",
        "items": [
            ("USA Number (TextNow)", 30),
            ("UK Number", 40),
            ("Canada Number", 35),
        ]
    },
    "ai": {
        "name": "🤖 AI Premium Service",
        "items": [
            ("ChatGPT Plus 1 Month", 200),
            ("Claude Pro 1 Month", 220),
            ("Midjourney Basic", 250),
        ]
    },
    "textnow": {
        "name": "🆓 TextNow Account",
        "items": [
            ("TextNow Fresh Account", 25),
            ("TextNow PVA Account", 45),
        ]
    },
}

# ─── সিম্পল ইন-মেমোরি ডেটাস্টোর ──────────────────────────────
users_db = {}   # user_id -> {"balance": 0, "orders": [], "referrer": None}
orders_db = []  # list of order dicts

def get_user(user_id):
    if user_id not in users_db:
        users_db[user_id] = {"balance": 0, "orders": [], "referrer": None}
    return users_db[user_id]

# ═══════════════════════════════════════════════════════════════
# ─── MAIN MENU ─────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

def main_menu_keyboard():
    keyboard = [
        [KeyboardButton("📧 Gmail Service"),      KeyboardButton("👤 Facebook Account")],
        [KeyboardButton("🔐 VPN/BPN Service"),     KeyboardButton("📱 Buy Mobile Numbers")],
        [KeyboardButton("🤖 AI Premium Service"),  KeyboardButton("🆓 TextNow Account")],
        [KeyboardButton("💰 Deposit"),             KeyboardButton("👤 My Account")],
        [KeyboardButton("👥 Refer & Earn"),        KeyboardButton("📢 Telegram Channel")],
        [KeyboardButton("🆘 Support")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid  = user.id
    data = get_user(uid)

    # রেফার চেক
    args = context.args
    if args and args[0].startswith("ref_"):
        ref_id = int(args[0].split("_")[1])
        if ref_id != uid and data["referrer"] is None:
            data["referrer"] = ref_id
            ref_data = get_user(ref_id)
            ref_data["balance"] += 10   # রেফার বোনাস ১০ টাকা
            try:
                await context.bot.send_message(
                    ref_id,
                    f"🎉 আপনার রেফার লিঙ্কে *{user.first_name}* যোগ দিয়েছেন!\n💸 আপনি *১০ টাকা* বোনাস পেয়েছেন!",
                    parse_mode="Markdown"
                )
            except:
                pass

    welcome = (
        f"👋 স্বাগতম, *{user.first_name}*!\n\n"
        "🛒 *Social Media Services Bot*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "বাংলাদেশের সেরা কম দামে সার্ভিস পান!\n\n"
        "নিচের মেনু থেকে আপনার পছন্দের সার্ভিস বেছে নিন 👇"
    )
    await update.message.reply_text(welcome, parse_mode="Markdown", reply_markup=main_menu_keyboard())


# ═══════════════════════════════════════════════════════════════
# ─── SERVICE HANDLERS ──────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def show_service(update: Update, context: ContextTypes.DEFAULT_TYPE, service_key: str):
    service = SERVICES[service_key]
    text = f"*{service['name']}*\n━━━━━━━━━━━━━━━━━━━━\n\n"
    keyboard = []
    for i, (item_name, price) in enumerate(service["items"]):
        text += f"• {item_name} — *{price} টাকা*\n"
        keyboard.append([InlineKeyboardButton(
            f"🛒 {item_name} ({price}৳)",
            callback_data=f"buy_{service_key}_{i}"
        )])
    keyboard.append([InlineKeyboardButton("🔙 ফিরে যান", callback_data="back_main")])
    await update.message.reply_text(text, parse_mode="Markdown",
                                     reply_markup=InlineKeyboardMarkup(keyboard))


# ═══════════════════════════════════════════════════════════════
# ─── CALLBACK QUERY HANDLER ────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data_str = query.data
    uid = query.from_user.id
    user_data = get_user(uid)

    # ── অর্ডার বাই ───────────────────────────────────────────
    if data_str.startswith("buy_"):
        _, service_key, idx = data_str.split("_", 2)
        idx = int(idx)
        service = SERVICES[service_key]
        item_name, price = service["items"][idx]

        if user_data["balance"] < price:
            await query.edit_message_text(
                f"❌ *ব্যালেন্স অপর্যাপ্ত!*\n\n"
                f"প্রয়োজন: *{price} টাকা*\n"
                f"আপনার ব্যালেন্স: *{user_data['balance']} টাকা*\n\n"
                f"💰 ডিপোজিট করতে /deposit লিখুন।",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("💰 ডিপোজিট করুন", callback_data="deposit")
                ]])
            )
            return

        # ব্যালেন্স কাটো ও অর্ডার তৈরি করো
        user_data["balance"] -= price
        order = {
            "id": len(orders_db) + 1,
            "user_id": uid,
            "service": service_key,
            "item": item_name,
            "price": price,
            "status": "pending"
        }
        orders_db.append(order)
        user_data["orders"].append(order["id"])

        await query.edit_message_text(
            f"✅ *অর্ডার সফল হয়েছে!*\n\n"
            f"📦 সার্ভিস: *{item_name}*\n"
            f"💸 মূল্য: *{price} টাকা*\n"
            f"🔢 অর্ডার ID: *#{order['id']}*\n\n"
            f"অ্যাডমিন শীঘ্রই আপনাকে ডেলিভারি দেবেন।\n"
            f"সমস্যায় /support লিখুন।",
            parse_mode="Markdown"
        )
        # অ্যাডমিনকে নোটিফাই করো
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"🔔 *নতুন অর্ডার!*\n"
                f"👤 User: [{query.from_user.first_name}](tg://user?id={uid}) (`{uid}`)\n"
                f"📦 সার্ভিস: {item_name}\n"
                f"💸 মূল্য: {price}৳\n"
                f"🔢 Order ID: #{order['id']}",
                parse_mode="Markdown"
            )
        except:
            pass

    elif data_str == "deposit":
        await show_deposit(query)

    elif data_str == "back_main":
        await query.edit_message_text("মেনু থেকে সার্ভিস বেছে নিন 👇")


async def show_deposit(query_or_msg, is_message=False):
    text = (
        "💰 *ডিপোজিট করুন*\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🔹 *bKash:* 01XXXXXXXXX (Personal)\n"
        "🔹 *Nagad:* 01XXXXXXXXX\n"
        "🔹 *Rocket:* 01XXXXXXXXX\n\n"
        "📌 পেমেন্ট করার পর স্ক্রিনশট সহ /support এ যোগাযোগ করুন।\n\n"
        "⚠️ সর্বনিম্ন ডিপোজিট: *৳৩০*"
    )
    if is_message:
        await query_or_msg.reply_text(text, parse_mode="Markdown")
    else:
        await query_or_msg.edit_message_text(text, parse_mode="Markdown")


# ═══════════════════════════════════════════════════════════════
# ─── TEXT MESSAGE ROUTER ───────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def message_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    routes = {
        "📧 Gmail Service":      lambda: show_service(update, context, "gmail"),
        "👤 Facebook Account":   lambda: show_service(update, context, "facebook"),
        "🔐 VPN/BPN Service":    lambda: show_service(update, context, "vpn"),
        "📱 Buy Mobile Numbers": lambda: show_service(update, context, "mobile"),
        "🤖 AI Premium Service": lambda: show_service(update, context, "ai"),
        "🆓 TextNow Account":    lambda: show_service(update, context, "textnow"),
        "💰 Deposit":            lambda: show_deposit(update.message, is_message=True),
        "👤 My Account":         lambda: show_account(update, context),
        "👥 Refer & Earn":       lambda: show_refer(update, context),
        "📢 Telegram Channel":   lambda: show_channel(update, context),
        "🆘 Support":            lambda: show_support(update, context),
    }

    handler = routes.get(text)
    if handler:
        await handler()
    else:
        await update.message.reply_text("❓ অজানা কমান্ড। /start লিখুন।")


# ═══════════════════════════════════════════════════════════════
# ─── ACCOUNT ───────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def show_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    data = get_user(uid)
    orders_count = len(data["orders"])
    text = (
        f"👤 *আপনার অ্যাকাউন্ট*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 User ID: `{uid}`\n"
        f"💰 ব্যালেন্স: *{data['balance']} টাকা*\n"
        f"📦 মোট অর্ডার: *{orders_count}*\n\n"
        f"💰 ব্যালেন্স যোগ করতে /deposit লিখুন।"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ═══════════════════════════════════════════════════════════════
# ─── REFER ─────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def show_refer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    bot_username = (await context.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    text = (
        f"👥 *Refer & Earn প্রোগ্রাম*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"আপনার রেফার লিঙ্ক:\n`{ref_link}`\n\n"
        f"✅ প্রতি রেফারে পাবেন: *১০ টাকা বোনাস*\n\n"
        f"📌 লিঙ্কটি বন্ধুদের সাথে শেয়ার করুন!"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ═══════════════════════════════════════════════════════════════
# ─── SUPPORT & CHANNEL ─────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

async def show_support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🆘 *সাপোর্ট*\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📩 অ্যাডমিনের সাথে যোগাযোগ করুন:\n"
        "@YourAdminUsername\n\n"   # ← আপনার অ্যাডমিন ইউজারনেম দিন
        "⏰ সাপোর্ট সময়: সকাল ৮টা – রাত ১২টা"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def show_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📢 *আমাদের Telegram Channel*\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "সর্বশেষ অফার ও আপডেট পেতে চ্যানেলে জয়েন করুন:\n"
        "👉 https://t.me/YourChannelLink"   # ← আপনার চ্যানেল লিঙ্ক দিন
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ═══════════════════════════════════════════════════════════════
# ─── ADMIN: ব্যালেন্স যোগ ──────────────────────────────────────
# ═══════════════════════════════════════════════════════════════
# ব্যবহার: /addbalance <user_id> <amount>

async def add_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ আপনি অ্যাডমিন নন।")
        return
    try:
        target_id = int(context.args[0])
        amount    = int(context.args[1])
        data = get_user(target_id)
        data["balance"] += amount
        await update.message.reply_text(f"✅ User `{target_id}` কে *{amount} টাকা* যোগ করা হয়েছে।", parse_mode="Markdown")
        await context.bot.send_message(target_id, f"💸 আপনার অ্যাকাউন্টে *{amount} টাকা* যোগ হয়েছে!\nবর্তমান ব্যালেন্স: *{data['balance']} টাকা*", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ ব্যবহার: /addbalance <user_id> <amount>\nError: {e}")


# ═══════════════════════════════════════════════════════════════
# ─── MAIN ──────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start",      start))
    app.add_handler(CommandHandler("addbalance", add_balance))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_router))

    logger.info("✅ বট চালু হয়েছে...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
