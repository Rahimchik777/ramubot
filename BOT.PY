import logging
import sqlite3
from datetime import datetime
from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton, 
    ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, ConversationHandler, filters
)

# ==========================================
# 1. SOZLAMALAR
# ==========================================
TOKEN = "9276184310:AAFtxaw_Q3CC1ltsXjRG5n16xzUnbniAR1o"
ADMIN_ID = 8775865105

PRICES = {
    "bw_print": {"name": "🖨 BW print (Oq-qora)", "price": 1000, "unit": "bet"},
    "presentation": {"name": "📊 Taqdimot (Slayd)", "price": 2000, "unit": "slayd"},
    "referat": {"name": "📝 Реферат тайёрлаш", "price": 5000, "unit": "dona"},
    "music": {"name": "🎵 Fleshkaga musiqa", "price": 1000, "unit": "trek"},
    "typing": {"name": "📝 Matn terish", "price": 4000, "unit": "bet"}
}

# ==========================================
# 2. BAZA BILAN ISHLASH
# ==========================================
class Database:
    def __init__(self, db_file="rp_service.db"):
        self.conn = sqlite3.connect(db_file, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT, join_date TEXT)")
        self.cursor.execute("CREATE TABLE IF NOT EXISTS orders (order_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, service_type TEXT, quantity INTEGER, total_price INTEGER, status TEXT DEFAULT 'Kutilmoqda', order_date TEXT)")
        self.conn.commit()

    def add_user(self, user_id, username, full_name):
        self.cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        if not self.cursor.fetchone():
            date_now = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.cursor.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (user_id, username, full_name, date_now))
            self.conn.commit()

    def create_order(self, user_id, service_type, quantity, total_price):
        date_now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute("INSERT INTO orders (user_id, service_type, quantity, total_price, order_date) VALUES (?, ?, ?, ?, ?)", (user_id, service_type, quantity, total_price, date_now))
        self.conn.commit()
        return self.cursor.lastrowid

    def update_order_status(self, order_id, status):
        self.cursor.execute("UPDATE orders SET status = ? WHERE order_id = ?", (status, order_id))
        self.conn.commit()

    def get_user_stats(self, user_id):
        self.cursor.execute("SELECT COUNT(*), SUM(total_price) FROM orders WHERE user_id = ? AND status = 'Tayyor'", (user_id,))
        return self.cursor.fetchone()

    def get_admin_stats(self):
        self.cursor.execute("SELECT COUNT(*) FROM users")
        users_count = self.cursor.fetchone()[0]
        self.cursor.execute("SELECT COUNT(*), SUM(total_price) FROM orders WHERE status = 'Tayyor'")
        orders_data = self.cursor.fetchone()
        return users_count, orders_data[0] or 0, orders_data[1] or 0

db = Database()

# ==========================================
# 3. KLAVIATURALAR
# ==========================================
def get_main_kb():
    return ReplyKeyboardMarkup([[KeyboardButton("🛒 Xizmat buyurtma qilish")], [KeyboardButton("📋 Narxlar"), KeyboardButton("👤 Mening profilim")], [KeyboardButton("ℹ️ Aloqa va Ma'lumot")]], resize_keyboard=True)

def get_cancel_kb():
    return ReplyKeyboardMarkup([[KeyboardButton("❌ Bekor qilish")]], resize_keyboard=True)

def get_services_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton(text=v["name"], callback_data=f"srv_{k}")] for k, v in PRICES.items()])

def get_confirm_kb():
    return ReplyKeyboardMarkup([[KeyboardButton("✅ Buyurtmani tasdiqlash")], [KeyboardButton("❌ Bekor qilish")]], resize_keyboard=True)

def get_admin_order_kb(order_id, user_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton("▶️ Qabul qilish", callback_data=f"adm_work_{order_id}_{user_id}")], [InlineKeyboardButton("✅ Tayyor", callback_data=f"adm_done_{order_id}_{user_id}")], [InlineKeyboardButton("❌ Rad etish", callback_data=f"adm_reject_{order_id}_{user_id}")]])

def get_reply_to_user_kb(user_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton("✉️ Javob yozish", callback_data=f"reply_to_{user_id}")]])

# ==========================================
# 4. HOLATLAR (STATES)
# ==========================================
CHOOSING_SERVICE, ENTERING_QTY, SENDING_FILE, ADDING_COMMENT, CONFIRMING, ADMIN_REPLYING = range(6)

# ==========================================
# 5. HANDLERS
# ==========================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    db.add_user(update.effective_user.id, update.effective_user.username, update.effective_user.full_name)
    text = f"👋 **Assalomu alaykum, {update.effective_user.first_name}!**\n\n**RP SERVICE** botiga xush kelibsiz.\nQuyidagi menyudan kerakli bo'limni tanlang 👇"
    await update.message.reply_text(text, reply_markup=get_main_kb(), parse_mode="Markdown")

async def info_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "📍 **RP SERVICE**\n\n👤 Admin: Lord Rahim\n📞 Telegram: @aabd_342\n🏢 Manzil: Farg'ona, 42-maktab hududi"
    await update.message.reply_text(text, parse_mode="Markdown")

async def price_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "📋 **RP SERVICE Narxlari:**\n\n"
    for k, v in PRICES.items():
        if k == "presentation": text += f"{v['name']} — 20 000 so'm (10 slayd), keyin {v['price']} so'm/{v['unit']}\n"
        elif k == "music": text += f"{v['name']} — {v['price']} so'm/{v['unit']} (To'plam 30 trek - 15 000 so'm)\n"
        else: text += f"{v['name']} — {v['price']} so'm/{v['unit']}\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def profile_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    stats = db.get_user_stats(update.effective_user.id)
    text = f"👤 **Mijoz:** {update.effective_user.full_name}\n\n📦 Bajarilgan: {stats[0] or 0} ta\n💸 Sarflangan: {stats[1] or 0:,.0f} so'm"
    await update.message.reply_text(text, parse_mode="Markdown")

# --- BUYURTMA BERISH ---
async def start_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("O'zingizga kerakli xizmatni tanlang:", reply_markup=get_services_kb())
    return CHOOSING_SERVICE

async def process_service_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    service_key = query.data.replace("srv_", "")
    service_info = PRICES[service_key]
    context.user_data.update({"service_key": service_key, "service_name": service_info["name"], "price": service_info["price"]})
    await query.message.edit_text(f"Tanladingiz: **{service_info['name']}**\n\nMiqdorni kiriting ({service_info['unit']}).")
    await query.message.reply_text("Bekor qilish uchun pastdagi tugmani bosing.", reply_markup=get_cancel_kb())
    return ENTERING_QTY

async def process_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit():
        await update.message.reply_text("⚠️ Iltimos, faqat raqam kiriting.")
        return ENTERING_QTY
    qty = int(update.message.text)
    base_price = context.user_data['price']
    
    if context.user_data['service_key'] == "presentation": total_price = 20000 if qty <= 10 else 20000 + ((qty - 10) * base_price)
    elif context.user_data['service_key'] == "music" and qty >= 30: total_price = 15000 + ((qty - 30) * base_price)
    else: total_price = qty * base_price

    context.user_data.update({"quantity": qty, "total_price": total_price})
    await update.message.reply_text(f"🧾 Taxminiy summa: **{total_price:,.0f} so'm**\n\nEndi faylni yuboring (hujjat yoki rasm).\nAgar fayl kerak bo'lmasa 'Yoq' deb yozing.", parse_mode="Markdown")
    return SENDING_FILE

async def process_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.document:
        context.user_data.update({"file_id": update.message.document.file_id, "file_type": "document"})
    elif update.message.photo:
        context.user_data.update({"file_id": update.message.photo[-1].file_id, "file_type": "photo"})
    else:
        context.user_data.update({"file_id": None, "file_type": "text"})
    await update.message.reply_text("Buyurtma uchun izoh yozing.\nIzoh yo'q bo'lsa '-' yuboring.")
    return ADDING_COMMENT

async def process_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["comment"] = update.message.text or update.message.caption
    data = context.user_data
    text = f"📋 **BUYURTMANI TEKSHIRISH**\n\n📌 Xizmat: {data['service_name']}\n🔢 Miqdor: {data['quantity']}\n💬 Izoh: {data['comment']}\n\n💰 **Jami: {data['total_price']:,.0f} so'm**\n\nTasdiqlang."
    await update.message.reply_text(text, reply_markup=get_confirm_kb(), parse_mode="Markdown")
    return CONFIRMING

async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("🚫 Bekor qilindi.", reply_markup=get_main_kb())
    return ConversationHandler.END

async def finalize_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = context.user_data
    order_id = db.create_order(update.effective_user.id, data['service_key'], data['quantity'], data['total_price'])
    admin_text = f"🚨 **YANGI BUYURTMA #{order_id}**\n\n👤 Mijoz: {update.effective_user.full_name} (@{update.effective_user.username})\n📌 Xizmat: {data['service_name']}\n🔢 Miqdor: {data['quantity']}\n💬 Izoh: {data['comment']}\n\n💰 **Summa: {data['total_price']:,.0f} so'm**"
    
    try:
        if data.get('file_id'):
            if data['file_type'] == "document": await context.bot.send_document(ADMIN_ID, document=data['file_id'], caption=admin_text, reply_markup=get_admin_order_kb(order_id, update.effective_user.id))
            elif data['file_type'] == "photo": await context.bot.send_photo(ADMIN_ID, photo=data['file_id'], caption=admin_text, reply_markup=get_admin_order_kb(order_id, update.effective_user.id))
        else: await context.bot.send_message(ADMIN_ID, admin_text, reply_markup=get_admin_order_kb(order_id, update.effective_user.id))
        await update.message.reply_text(f"✅ **Buyurtma #{order_id} qabul qilindi!**", reply_markup=get_main_kb(), parse_mode="Markdown")
    except: await update.message.reply_text("Xatolik, lekin buyurtma saqlandi.", reply_markup=get_main_kb())
    return ConversationHandler.END

# --- ADMIN PANEL ---
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    users_c, orders_c, total_money = db.get_admin_stats()
    text = f"👑 **LORD RAHIM - ADMIN PANEL** 👑\n\n👥 Mijozlar: {users_c} ta\n📦 Buyurtmalar: {orders_c} ta\n💰 Daromad: {total_money:,.0f} so'm"
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_order_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != ADMIN_ID: return
    await query.answer()
    parts = query.data.split("_")
    action, order_id, user_id = parts[1], int(parts[2]), int(parts[3])

    if action == "work":
        db.update_order_status(order_id, "Ishlanmoqda")
        await context.bot.send_message(user_id, f"🟡 Sizning **#{order_id}** buyurtmangiz ustida ish boshlandi!")
        await query.message.edit_reply_markup(reply_markup=None)
    elif action == "done":
        db.update_order_status(order_id, "Tayyor")
        await context.bot.send_message(user_id, f"🟢 **Buyurtma #{order_id} TAYYOR!** 🎉")
        await query.message.edit_reply_markup(reply_markup=None)
    elif action == "reject":
        db.update_order_status(order_id, "Rad etildi")
        await context.bot.send_message(user_id, f"🔴 Sizning **#{order_id}** buyurtmangiz bekor qilindi.")
        await query.message.edit_reply_markup(reply_markup=None)

# --- CHAT ---
async def forward_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id == ADMIN_ID: return
    user_info = f"{update.effective_user.full_name} (@{update.effective_user.username})"
    await update.message.reply_text("📨 Xabaringiz adminga yuborildi.")
    await context.bot.send_message(ADMIN_ID, f"📩 **Mijozdan xabar:**\n👤 {user_info}", parse_mode="Markdown")
    await update.message.copy(chat_id=ADMIN_ID, reply_markup=get_reply_to_user_kb(update.effective_user.id))

async def admin_wants_to_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != ADMIN_ID: return
    await query.answer()
    context.user_data["reply_user_id"] = int(query.data.replace("reply_to_", ""))
    await query.message.reply_text("📝 Mijozga javob yuboring:")
    return ADMIN_REPLYING

async def admin_send_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = context.user_data.get("reply_user_id")
    try:
        await context.bot.send_message(user_id, "👨‍💻 **Admin (Lord Rahim) dan javob:**", parse_mode="Markdown")
        await update.message.copy(chat_id=user_id)
        await update.message.reply_text("✅ Javob yuborildi!")
    except: await update.message.reply_text("❌ Xatolik.")
    return ConversationHandler.END

# ==========================================
# 6. RUN BOT
# ==========================================
def main():
    logging.basicConfig(level=logging.INFO)
    app = Application.builder().token(TOKEN).build()

    # Обработчик заказов
    order_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🛒 Xizmat buyurtma qilish$"), start_order)],
        states={
            CHOOSING_SERVICE: [CallbackQueryHandler(process_service_choice, pattern="^srv_")],
            ENTERING_QTY: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_quantity)],
            SENDING_FILE: [MessageHandler(filters.ALL & ~filters.COMMAND, process_file)],
            ADDING_COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_comment)],
            CONFIRMING: [MessageHandler(filters.Regex("^✅ Buyurtmani tasdiqlash$"), finalize_order)],
        },
        fallbacks=[MessageHandler(filters.Regex("^❌ Bekor qilish$"), cancel_order)]
    )

    # Обработчик ответов админа
    reply_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_wants_to_reply, pattern="^reply_to_")],
        states={ADMIN_REPLYING: [MessageHandler(filters.ALL & ~filters.COMMAND, admin_send_reply)]},
        fallbacks=[]
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(order_conv)
    app.add_handler(reply_conv)
    
    app.add_handler(MessageHandler(filters.Regex("^📋 Narxlar$"), price_handler))
    app.add_handler(MessageHandler(filters.Regex("^👤 Mening profilim$"), profile_handler))
    app.add_handler(MessageHandler(filters.Regex("^ℹ️ Aloqa va Ma'lumot$"), info_handler))
    
    app.add_handler(CallbackQueryHandler(admin_order_action, pattern="^adm_"))
    
    # Пересылка сообщений админу (если не админ)
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.User(ADMIN_ID) & ~filters.COMMAND, forward_to_admin))

    print("🚀 RP SERVICE BOT ISHGA TUSHDI!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()