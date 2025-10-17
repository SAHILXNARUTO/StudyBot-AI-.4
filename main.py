# main.py — StudyBot AI (Enhanced with New Welcome & Broadcast - Final Version)
import os
from telegram import InputFile, Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes, ConversationHandler
)
import logging
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Gemini AI
import google.generativeai as genai

# Database
import database

# ---------- Setup ----------
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ADMIN_NAME = os.getenv("ADMIN_NAME", "Sahil7")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize database
database.init_db()

# Conversation states
UPLOAD_FILE, UPLOAD_METADATA, SEARCH_MODE, AI_MODE, BROADCAST_MESSAGE = range(5)

# Keyboards
menu = ReplyKeyboardMarkup(
    [
        ["📚 Upload Notes", "🔍 Find Notes"],
        ["🤖 AI Study Help", "💎 Buy Premium"],
        ["👤 Profile", "📞 Contact Admin"]
    ],
    resize_keyboard=True
)

admin_menu = ReplyKeyboardMarkup(
    [
        ["📊 Bot Stats", "👥 User Management"],
        ["📢 Broadcast", "🔙 Main Menu"]
    ],
    resize_keyboard=True
)

broadcast_menu = ReplyKeyboardMarkup(
    [
        ["📢 All Users", "💎 Premium Users"],
        ["🎯 Active This Week", "🔙 Admin Menu"]
    ],
    resize_keyboard=True
)

app = ApplicationBuilder().token(BOT_TOKEN).build()

# ---------- HELPER FUNCTIONS ----------
def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID

# ---------- PAYMENT NOTIFICATION SYSTEM ----------

async def handle_payment_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    message_text = update.message.text or ""
    
    skip_buttons = [
        "📚 Upload Notes", "🔍 Find Notes", "🤖 AI Study Help", "💎 Buy Premium",
        "👤 Profile", "📞 Contact Admin", "🔙 Main Menu", "📊 Bot Stats",
        "👥 User Management", "📢 Broadcast", "📢 All Users", "💎 Premium Users",
        "🎯 Active This Week", "❌ Cancel Broadcast"
    ]
    
    if message_text.startswith('/') or message_text in skip_buttons:
        return
    
    payment_keywords = [
        "paid", "payment", "done", "sent", "transferred",
        "upi", "gpay", "phonepe", "paytm", "completed",
        "receipt", "screenshot", "transaction", "txn"
    ]
    
    has_payment_text = any(keyword in message_text.lower() for keyword in payment_keywords)
    has_media = bool(update.message.photo or update.message.document)
    
    if has_payment_text or has_media:
        user_info = (
            f"👤 *Payment Received*\n\n"
            f"🆔 User ID: `{user.id}`\n"
            f"📛 Name: {user.first_name}\n"
            f"📧 Username: @{user.username or 'No username'}\n"
            f"💬 Message: {message_text[:100] if message_text else 'Media file'}\n\n"
            f"💎 *Activate Premium:*\n"
            f"`/setpremium {user.id} 30`\n\n"
            f"📞 Contact: @{user.username or 'No username'}"
        )
        
        try:
            if update.message.photo:
                photo = update.message.photo[-1]
                await context.bot.send_photo(
                    ADMIN_ID, photo.file_id, caption=user_info, parse_mode="Markdown"
                )
            elif update.message.document:
                await context.bot.send_document(
                    ADMIN_ID, update.message.document.file_id, caption=user_info, parse_mode="Markdown"
                )
            else:
                await context.bot.send_message(ADMIN_ID, user_info, parse_mode="Markdown")
            
            await update.message.reply_text(
                "✅ *Payment received!*\n\n"
                "I've notified the admin. Your premium will be activated shortly.\n\n"
                "⏰ Usually within 5-10 minutes\n"
                "📞 Contact @Sahil7CR7 if any delay",
                parse_mode="Markdown"
            )
            
        except Exception as e:
            logger.error(f"Payment notification failed: {e}")
            await update.message.reply_text(
                "❌ Could not notify admin. Please DM @Sahil7CR7 directly with your payment proof!"
            )

# ---------- USER COMMANDS ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    database.add_user(user)

    # 1) Send welcome banner image (if file exists)
    image_path = os.path.join(os.path.dirname(__file__), "welcome_banner.png")
    if os.path.exists(image_path):
        try:
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=InputFile(image_path),
                caption="👋 *Welcome to StudyBot AI!* \nYour smart study companion is ready. Use the menu below to get started!",
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Failed to send banner image: {e}")
    else:
        logger.info("welcome_banner.png not found — skipping image send")

    # 2) Then send the normal text + menu
    if is_admin(user.id):
        database.set_premium(ADMIN_ID, 365)
        welcome_text = "👑 *Welcome Admin!* Use /help for admin commands."
    else:
        welcome_text = (
            "🎉 *Welcome to StudyBot AI – Your Learning Adventure Begins! 🎉*\n\n"
            "🌱 *Discover Your Potential:*\n"
            "📖 Upload & Explore Notes\n"
            "🧠 AI-Powered Help (Premium Boost!)\n"
            "💎 Unlock Premium Magic\n\n"
            "🚀 *Dive In!* Tap the buttons below or type /help to start your journey! 🌟"
        )

    await update.message.reply_text(welcome_text, parse_mode="Markdown", reply_markup=menu)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    help_text = "📚 *StudyBot AI Commands*\n\n"
    
    if is_admin(user.id):
        help_text += (
            "👑 *Admin Commands:*\n"
            "/admin - Admin panel\n"
            "/premiumlist - Premium users\n"
            "/userslist - Recent active users\n"
            "/topuploaders - Top contributors\n"
            "/finduser <username> - Find user info\n"
            "/deletenote <id> - Delete note\n"
            "/broadcast - Send message to all users\n"
            "/rewardtop - Weekly rewards\n"
            "/setpremium <id> <days> - Grant premium\n"
            "/getid - Get user ID\n"
            "/stats - Bot statistics\n"
            "/aistatus - Check AI status\n\n"
        )
    
    help_text += (
        "👤 *User Commands:*\n"
        "/start - Start bot\n"
        "/upload - Upload notes\n"
        "/search - Find notes\n"
        "/browse - Browse by class\n"
        "/profile - Your profile\n"
        "/top - Leaderboard\n"
        "/weekly - Weekly ranking\n"
        "/buy - Premium plans\n"
        "/ai - AI Study Help\n"
        "/contact - Contact admin\n\n"
        "💡 *Or use the menu buttons below!*"
    )
    
    await update.message.reply_text(help_text, parse_mode="Markdown", reply_markup=menu)

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    prof = database.get_profile(user.id)
    
    if not prof:
        await update.message.reply_text("❌ Profile not found.")
        return
        
    points, weekly_points, premium, expiry, uploads, searches = prof
    status = "✅ Active" if premium else "❌ Not Active"
    
    profile_text = (
        f"👤 *Profile*\n\n"
        f"🆔: @{user.username or 'User'}\n"
        f"💰 Points: {points}\n"
        f"📈 Weekly: {weekly_points}\n"
        f"📚 Uploads: {uploads}\n"
        f"💎 Premium: {status}\n"
        f"⏰ Expires: {expiry or '—'}"
    )
    
    if is_admin(user.id):
        profile_text = "👑 *ADMIN*\n\n" + profile_text
    
    await update.message.reply_text(profile_text, parse_mode="Markdown")

async def contact_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📞 Contact Admin: @Sahil7CR7")

# ---------- UPLOAD NOTES SYSTEM ----------

async def upload_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📤 *Upload Notes*\n\n"
        "Send your PDF/DOCX file now.\n"
        "Use /cancel to stop.",
        parse_mode="Markdown"
    )
    return UPLOAD_FILE

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = update.message.document
    
    if not file:
        await update.message.reply_text("❌ Please send a PDF/DOCX file.")
        return UPLOAD_FILE
    
    file_name = file.file_name or ""
    file_extension = os.path.splitext(file_name)[1].lower()
    
    if file_extension not in ['.pdf', '.docx']:
        await update.message.reply_text("❌ Only PDF/DOCX files supported.")
        return UPLOAD_FILE
    
    context.user_data["file_id"] = file.file_id
    context.user_data["file_name"] = file_name
    
    await update.message.reply_text(
        "✅ File received! Now send:\n\n"
        "`class, subject, title`\n\n"
        "Example: `10, Science, Motion Notes`",
        parse_mode="Markdown"
    )
    return UPLOAD_METADATA

async def handle_metadata(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "file_id" not in context.user_data:
        await update.message.reply_text("❌ Please send a file first.")
        return ConversationHandler.END
    
    try:
        text = update.message.text.strip()
        parts = [p.strip() for p in text.split(",", 2)]
        
        if len(parts) != 3:
            await update.message.reply_text("❌ Use: class, subject, title")
            return UPLOAD_METADATA
        
        cls, subj, title = parts
        
        if not all([cls, subj, title]):
            await update.message.reply_text("❌ All fields required!")
            return UPLOAD_METADATA
        
        file_id = context.user_data["file_id"]
        file_name = context.user_data.get("file_name")
        user_id = update.message.from_user.id
        
        # Ensure user is in database
        if not database.get_profile(user_id):
            database.add_user({'id': user_id, 'first_name': update.message.from_user.first_name})
        
        success = database.save_note(cls, subj, title, file_id, user_id, file_name)
        
        if success:
            await update.message.reply_text(
                f"✅ Note saved!\n"
                f"📚 {title}\n"
                f"🏫 Class {cls} | {subj}\n"
                f"💰 +10 points!",
                reply_markup=menu
            )
        else:
            await update.message.reply_text(
                "❌ Failed to save note. Contact admin if issue persists. Check logs for details."
            )
        
        context.user_data.clear()
        return ConversationHandler.END
        
    except Exception as e:
        logger.error(f"Error in handle_metadata: {e}")
        await update.message.reply_text(
            "❌ An error occurred while saving. Contact admin."
        )
        context.user_data.clear()
        return ConversationHandler.END

# ---------- FIND NOTES SYSTEM ----------

async def find_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔍 *Find Notes*\n\n"
        "Send a subject or topic to search:\n\n"
        "Examples: Science, Math, Physics...",
        parse_mode="Markdown"
    )
    return SEARCH_MODE

async def search_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    topic = update.message.text.strip()
    
    if len(topic) < 2:
        await update.message.reply_text("❌ Enter at least 2 characters.")
        return SEARCH_MODE
    
    await update.message.reply_text(f"🔍 Searching for '{topic}'...")
    
    notes = database.search_notes(topic)
    
    if not notes:
        await update.message.reply_text(
            f"❌ No notes found for '{topic}'.\n"
            "Try different keywords.",
            reply_markup=menu
        )
        return ConversationHandler.END
    
    await update.message.reply_text(f"📚 Found {len(notes)} note(s):")
    
    for cls, subj, title, file_id in notes[:10]:
        try:
            await update.message.reply_document(
                document=file_id,
                caption=f"📘 {title}\n🏫 Class: {cls}\n📖 Subject: {subj}"
            )
        except Exception as e:
            logger.error(f"Error sending note: {e}")
    
    await update.message.reply_text("✅ Search completed!", reply_markup=menu)
    return ConversationHandler.END

# ---------- AI STUDY HELP ----------

async def ai_study_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    if not database.is_premium(user_id) and not is_admin(user_id):
        await update.message.reply_text(
            "🔒 *Premium Feature*\n\n"
            "AI Study Help requires premium.\n"
            "Use '💎 Buy Premium' to unlock!",
            parse_mode="Markdown",
            reply_markup=menu
        )
        return
    
    if not GEMINI_API_KEY:
        await update.message.reply_text(
            "❌ AI service unavailable.\n"
            "Contact admin for setup.",
            reply_markup=menu
        )
        return
    
    ai_image_path = os.path.join(os.path.dirname(__file__), "ai_welcome_banner.png")
    welcome_banner = (
        "🌟 *AI STUDY HELPER ACTIVATED* 🌟\n\n"
        "🧠 *Smart Learning Assistant*\n"
        "📚 *Subject Expert*\n" 
        "💡 *Instant Explanations*\n\n"
        "🎯 *How to get the best answers:*\n"
        "• Ask specific questions\n"
        "• Request examples\n"
        "• Ask for step-by-step explanations\n"
        "• Request summaries\n\n"
        "📝 *Example Questions:*\n"
        "• \"Explain photosynthesis in simple terms\"\n"
        "• \"What is Newton's first law of motion?\"\n"
        "• \"Help me understand algebra equations\"\n"
        "• \"Explain the water cycle step by step\"\n\n"
        "🤖 *Now send your study question below:*"
    )
    if os.path.exists(ai_image_path):
        try:
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=InputFile(ai_image_path),
                caption=welcome_banner,
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Failed to send AI banner image: {e}")
            await update.message.reply_text(welcome_banner, parse_mode="Markdown")
    else:
        logger.info("ai_welcome_banner.png not found — sending text only")
        await update.message.reply_text(welcome_banner, parse_mode="Markdown")
    
    return AI_MODE

async def handle_ai_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text.strip()
    
    if len(question) < 5:
        await update.message.reply_text("❌ Please ask a longer question.")
        return AI_MODE
    
    await update.message.reply_text("🤖 Thinking...")
    
    try:
        model = genai.GenerativeModel("gemini-2.0-flash")
        response = model.generate_content(
            f"Explain this in simple terms for students: {question}. "
            f"Keep it clear and under 1500 characters."
        )
        
        if response.text:
            text = response.text
            if len(text) > 4000:
                chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
                for chunk in chunks:
                    await update.message.reply_text(chunk)
            else:
                await update.message.reply_text(text)
        else:
            await update.message.reply_text("❌ No response from AI.")
    
    except Exception as e:
        await update.message.reply_text(
            f"⚠️ AI Error: {str(e)[:100]}...\n"
            "Please try again later.",
            reply_markup=menu
        )
    
    await update.message.reply_text("🤖 Need more help? Ask another question!", reply_markup=menu)
    return ConversationHandler.END

# ---------- AI STATUS CHECKER ----------

async def check_ai_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    if not GEMINI_API_KEY:
        await update.message.reply_text("❌ Gemini API Key not set.")
        return
    
    try:
        await update.message.reply_text("🔍 Checking AI models...")
        
        available_models = genai.list_models()
        model_names = [model.name for model in available_models]
        
        text = "🤖 *Available AI Models:*\n\n"
        for i, model_name in enumerate(model_names[:10]):
            text += f"• `{model_name}`\n"
        
        if len(model_names) > 10:
            text += f"\n... and {len(model_names) - 10} more models"
        
        text += f"\n\n✅ Total models available: {len(model_names)}"
        
        try:
            if model_names:
                test_model = genai.GenerativeModel(model_names[0])
                test_response = test_model.generate_content("Say 'Hello' in one word.")
                text += f"\n\n🧪 Test response: ✅ Working - '{test_response.text}'"
            else:
                text += f"\n\n🧪 Test response: ❌ No models available"
        except Exception as e:
            text += f"\n\n🧪 Test response: ❌ Failed - {str(e)[:100]}"
        
        await update.message.reply_text(text, parse_mode="Markdown")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Error checking AI status: {str(e)}")

# ---------- PREMIUM SYSTEM ----------

async def buy_premium(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    
    keyboard = [
        [InlineKeyboardButton("💎 7 Days - ₹49", callback_data="plan_7")],
        [InlineKeyboardButton("💎 30 Days - ₹99", callback_data="plan_30")],
        [InlineKeyboardButton("💎 90 Days - ₹249", callback_data="plan_90")],
    ]
    
    payment_instructions = (
        f"💎 *Premium Plans for @{user.username or 'You'}*\n\n"
        f"🎯 *Choose your plan:*\n\n"
        f"1️⃣ *7 Days* - ₹49\n"
        f"2️⃣ *30 Days* - ₹99  🔥 Popular\n"
        f"3️⃣ *90 Days* - ₹249 💰 Best Value\n\n"
        f"💳 *Payment Method:*\n"
        f"Send payment via UPI to:\n"
        f"`gamingtechnical665@okaxis`\n\n"
        f"📱 *After Payment:*\n"
        f"1. Send 'Paid' message here\n"
        f"2. Or send payment screenshot\n"
        f"3. I'll auto-detect and notify admin\n\n"
        f"🆔 *Your User ID:* `{user.id}`\n"
        f"📞 *Support:* @Sahil7CR7\n\n"
        f"⚡ *Activation:* Within 5 minutes!"
    )
    
    await update.message.reply_text(
        payment_instructions,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_plan_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    plans = {
        "plan_7": ("₹49", 7, "7 Days"),
        "plan_30": ("₹99", 30, "30 Days"),
        "plan_90": ("₹249", 90, "90 Days"),
    }
    
    if query.data in plans:
        price, days, duration = plans[query.data]
        upi_id = "gamingtechnical665@okaxis"
        
        message = (
            f"🎯 *Selected: {duration} Plan - {price}*\n\n"
            f"👤 *For:* @{user.username or 'You'}\n"
            f"🆔 *Your ID:* `{user.id}`\n\n"
            f"💳 *Payment Steps:*\n"
            f"1. Send *{price}* to:\n`{upi_id}`\n\n"
            f"2. *Add note:*\n"
            f"`@{user.username or 'YourUsername'} - {duration}`\n\n"
            f"3. *After payment:*\n"
            f"   • Send 'Paid' here\n"
            f"   • Or send screenshot\n"
            f"   • I'll auto-notify admin\n\n"
            f"🆔 *Keep this ID:* `{user.id}`\n"
            f"📞 *Support:* @Sahil7CR7\n"
            f"⚡ *Fast activation!*"
        )
        
        await query.edit_message_text(message, parse_mode="Markdown")

# ---------- BROWSE NOTES ----------

async def browse_notes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    classes = ["6", "7", "8", "9", "10", "11", "12"]
    keyboard = [[InlineKeyboardButton(f"Class {c}", callback_data=f"browse_class:{c}")] for c in classes]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("📚 Browse by Class:", reply_markup=reply_markup)

async def browse_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data.startswith("browse_class:"):
        cls = query.data.split(":")[1]
        database.db.cur.execute("SELECT DISTINCT subject FROM notes WHERE class = ? AND is_active = 1", (cls,))
        subjects = [r["subject"] for r in database.db.cur.fetchall()]
        
        if not subjects:
            await query.edit_message_text(f"❌ No notes for Class {cls}.")
            return
        
        keyboard = [[InlineKeyboardButton(subj, callback_data=f"browse_subj:{cls}:{subj}")] for subj in subjects]
        keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="browse_back")])
        
        await query.edit_message_text(f"📖 Class {cls} - Subjects:", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif query.data.startswith("browse_subj:"):
        _, cls, subj = query.data.split(":")
        database.db.cur.execute(
            "SELECT title, file_id FROM notes WHERE class = ? AND subject = ? AND is_active = 1 LIMIT 10",
            (cls, subj)
        )
        notes = database.db.cur.fetchall()
        
        if not notes:
            await query.edit_message_text(f"❌ No notes for {subj}.")
            return
        
        for note in notes:
            try:
                await query.message.reply_document(
                    document=note["file_id"],
                    caption=f"📘 {note['title']}\n🏫 Class {cls} | {subj}"
                )
            except Exception as e:
                logger.error(f"Error sending note: {e}")
        
        await query.message.reply_text("✅ Notes delivered!", reply_markup=menu)
    
    elif query.data == "browse_back":
        await browse_notes(update, context)

# ---------- ADMIN PANEL ----------

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        await update.message.reply_text("❌ Admin only.")
        return
    
    stats = database.get_total_stats()
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = (
        f"Studybot, [{current_time}]\n"
        f"👑 *Admin Panel*\n\n"
        f"👥 Users: {stats['total_users']}\n"
        f"📚 Notes: {stats['total_notes']}\n"
        f"💎 Premium: {stats['premium_users']}\n"
        f"💰 Points: {stats['total_points']}\n\n"
        f"*New Commands:*\n"
        f"/userslist - Recent active users\n"
        f"/topuploaders - Top contributors\n"
        f"/finduser - Find user info\n"
        f"/deletenote - Delete note\n"
        f"/broadcast - Send announcements\n"
        f"/premiumlist - Premium users\n"
        f"/aistatus - Check AI status\n"
        f"/stats - Detailed stats"
    )
    
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=admin_menu)

# ---------- ADMIN COMMANDS ----------

async def users_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    recent_users = database.get_recent_users(10)
    
    if not recent_users:
        await update.message.reply_text("❌ No users found.")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = f"Studybot, [{current_time}]\n👥 *Last 10 Active Users*\n\n"
    for i, user in enumerate(recent_users):
        username = f"@{user['username']}" if user['username'] else f"User{user['user_id']}"
        name = user['first_name'] or "Unknown"
        text += f"{i+1}. {name} ({username})\n"
        text += f"   🆔: `{user['user_id']}`\n"
        text += f"   📍 Points: {user['points']}\n"
        text += f"   ⏰ Last: {user['last_active'][:10]}\n\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def top_uploaders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    uploaders = database.get_top_uploaders(10)
    
    if not uploaders:
        await update.message.reply_text("❌ No uploads yet.")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = f"Studybot, [{current_time}]\n🏆 *Top Uploaders*\n\n"
    for i, uploader in enumerate(uploaders):
        username = f"@{uploader['username']}" if uploader['username'] else f"User{uploader['user_id']}"
        name = uploader['first_name'] or "Unknown"
        count = uploader['total_uploads'] or 0
        text += f"{i+1}. {name} ({username})\n"
        text += f"   📚 Uploads: {count}\n"
        text += f"   🆔: `{uploader['user_id']}`\n\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def find_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/finduser <username or user_id>`\n\n"
            "Examples:\n"
            "`/finduser @sahil7cr7`\n"
            "`/finduser 123456789`",
            parse_mode="Markdown"
        )
        return
    
    search_term = context.args[0].strip()
    
    if search_term.startswith('@'):
        search_term = search_term[1:]
    
    if search_term.isdigit():
        database.db.cur.execute("""
            SELECT user_id, username, first_name, last_name, points, premium, premium_expiry,
                   last_active, first_seen
            FROM users 
            WHERE user_id = ?
        """, (int(search_term),))
    else:
        database.db.cur.execute("""
            SELECT user_id, username, first_name, last_name, points, premium, premium_expiry,
                   last_active, first_seen
            FROM users 
            WHERE username LIKE ? OR first_name LIKE ?
        """, (f"%{search_term}%", f"%{search_term}%"))
    
    users = database.db.cur.fetchall()
    
    if not users:
        await update.message.reply_text(f"❌ No user found for: {search_term}")
        return
    
    if len(users) > 5:
        await update.message.reply_text(f"🔍 Found {len(users)} users. Showing first 5:")
        users = users[:5]
    
    for user in users:
        premium_status = "✅ Active" if user['premium'] else "❌ Inactive"
        expiry = user['premium_expiry'] or "Never"
        created = user['first_seen'] or "Unknown"
        last_seen = user['last_active'] or "Never"
        
        current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
        text = (
            f"Studybot, [{current_time}]\n"
            f"👤 *User Found*\n\n"
            f"📛 Name: {user['first_name']} {user['last_name'] or ''}\n"
            f"📧 Username: @{user['username'] or 'No username'}\n"
            f"🆔 ID: `{user['user_id']}`\n"
            f"💰 Points: {user['points']}\n"
            f"💎 Premium: {premium_status}\n"
            f"⏰ Expires: {expiry[:10] if expiry != 'Never' else 'Never'}\n"
            f"📅 Joined: {created[:10]}\n"
            f"👀 Last Seen: {last_seen[:10]}"
        )
        
        await update.message.reply_text(text, parse_mode="Markdown")

async def delete_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    if not context.args:
        database.db.cur.execute("""
            SELECT id, class, subject, title, uploaded_by, upload_date 
            FROM notes 
            WHERE is_active = 1 
            ORDER BY upload_date DESC 
            LIMIT 5
        """)
        notes = database.db.cur.fetchall()
        
        if not notes:
            await update.message.reply_text("❌ No notes found.")
            return
        
        current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
        text = f"Studybot, [{current_time}]\n📚 *Recent Notes (Last 5)*\n\n"
        for note in notes:
            text += f"🆔 {note['id']}: {note['title']}\n"
            text += f"   🏫 Class {note['class']} | {note['subject']}\n"
            text += f"   👤 User: `{note['uploaded_by']}`\n"
            text += f"   📅 {note['upload_date'][:10]}\n\n"
        
        text += "Usage: `/deletenote <note_id>`"
        await update.message.reply_text(text, parse_mode="Markdown")
        return
    
    try:
        note_id = int(context.args[0])
        
        database.db.cur.execute("SELECT title, class, subject FROM notes WHERE id = ?", (note_id,))
        note = database.db.cur.fetchone()
        
        if not note:
            await update.message.reply_text(f"❌ Note ID {note_id} not found.")
            return
        
        database.db.cur.execute("UPDATE notes SET is_active = 0 WHERE id = ?", (note_id,))
        database.db.conn.commit()
        
        current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
        await update.message.reply_text(
            f"Studybot, [{current_time}]\n"
            f"✅ *Note Deleted*\n\n"
            f"📚 Title: {note['title']}\n"
            f"🏫 Class: {note['class']}\n"
            f"📖 Subject: {note['subject']}\n"
            f"🆔 Note ID: {note_id}",
            parse_mode="Markdown"
        )
        
    except ValueError:
        await update.message.reply_text("❌ Invalid note ID. Use numbers only.")

async def premium_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    database.db.cur.execute("SELECT user_id, username, premium_expiry FROM users WHERE premium = 1")
    users = database.db.cur.fetchall()
    
    if not users:
        await update.message.reply_text("❌ No premium users.")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = f"Studybot, [{current_time}]\n💎 *Premium Users:*\n\n"
    for user in users:
        username = f"@{user['username']}" if user['username'] else f"User{user['user_id']}"
        expiry = user['premium_expiry'] or "Unknown"
        text += f"👤 {username}\n🆔 {user['user_id']}\n⏰ {expiry[:10]}\n\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def set_premium_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        await update.message.reply_text("❌ Admin only.")
        return
    
    args = context.args
    if len(args) != 2:
        await update.message.reply_text(
            "Usage: `/setpremium <user_id> <days>`\n\n"
            "Example: `/setpremium 123456789 30`",
            parse_mode="Markdown"
        )
        return
    
    try:
        user_id, days = int(args[0]), int(args[1])
        success = database.set_premium(user_id, days)
        
        if success:
            database.db.cur.execute("SELECT username FROM users WHERE user_id = ?", (user_id,))
            user_data = database.db.cur.fetchone()
            username = f"@{user_data['username']}" if user_data and user_data['username'] else f"User{user_id}"
            
            current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
            await update.message.reply_text(
                f"Studybot, [{current_time}]\n"
                f"✅ *Premium Activated!*\n\n"
                f"👤 User: {username}\n"
                f"🆔 ID: `{user_id}`\n"
                f"⏰ Duration: {days} days\n"
                f"💎 Status: ✅ Active",
                parse_mode="Markdown"
            )
            
            try:
                await context.bot.send_message(
                    user_id,
                    f"🎉 *Premium Activated!*\n\n"
                    f"Your StudyBot AI Premium is now active!\n\n"
                    f"⏰ Duration: {days} days\n"
                    f"🤖 AI Help: ✅ Unlimited\n"
                    f"📚 Priority: ✅ Enabled\n\n"
                    f"Thank you for your payment! 🚀",
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.error(f"Could not notify user: {e}")
                
        else:
            await update.message.reply_text("❌ Failed to activate premium.")
            
    except ValueError:
        await update.message.reply_text("❌ Invalid user ID or days.")

async def reward_top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    await update.message.reply_text(f"Studybot, [{current_time}]\n🔄 Processing weekly rewards...")
    
    weekly_top = database.get_weekly_leaderboard(10)
    
    if not weekly_top:
        await update.message.reply_text("❌ No users this week.")
        return
    
    winners = []
    for i, user in enumerate(weekly_top[:3]):
        if i == 0:
            database.set_premium(user['user_id'], 7)
            database.add_points(user['user_id'], 100)
            winners.append({'user_id': user['user_id'], 'username': user['username'], 'rank': i+1,
                          'weekly_points': user['weekly_points'], 'reward_points': 100, 'reward_premium_days': 7})
        elif i == 1:
            database.add_points(user['user_id'], 50)
            winners.append({'user_id': user['user_id'], 'username': user['username'], 'rank': i+1,
                          'weekly_points': user['weekly_points'], 'reward_points': 50})
        else:
            database.add_points(user['user_id'], 25)
            winners.append({'user_id': user['user_id'], 'username': user['username'], 'rank': i+1,
                          'weekly_points': user['weekly_points'], 'reward_points': 25})
    
    database.record_weekly_winners(winners)
    database.reset_weekly_points()
    await update.message.reply_text(f"✅ Rewarded top {len(weekly_top)} users!")

async def bot_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        return
    
    stats = database.get_total_stats()
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = (
        f"Studybot, [{current_time}]\n"
        f"📊 *Bot Statistics*\n\n"
        f"👥 Total Users: {stats['total_users']}\n"
        f"📚 Total Notes: {stats['total_notes']}\n"
        f"💎 Premium Users: {stats['premium_users']}\n"
        f"💰 Total Points: {stats['total_points']}\n"
        f"📈 Weekly Points: {stats['total_weekly_points']}\n"
        f"🎯 Active This Week: {stats['active_weekly_users']}"
    )
    
    await update.message.reply_text(text, parse_mode="Markdown")

# ---------- BROADCAST SYSTEM ----------

async def broadcast_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.message.from_user.id):
        await update.message.reply_text("❌ Admin only.")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    await update.message.reply_text(
        f"Studybot, [{current_time}]\n"
        "📢 *Broadcast Message*\n\n"
        "Choose target audience:",
        parse_mode="Markdown",
        reply_markup=broadcast_menu
    )
    return BROADCAST_MESSAGE

async def handle_broadcast_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = update.message.text
    context.user_data['broadcast_target'] = choice
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    if choice == "📢 All Users":
        target_text = "all users"
    elif choice == "💎 Premium Users":
        target_text = "premium users"
    elif choice == "🎯 Active This Week":
        target_text = "users active this week"
    else:
        await update.message.reply_text(
            f"Studybot, [{current_time}]\n❌ Invalid choice.",
            reply_markup=admin_menu
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        f"Studybot, [{current_time}]\n"
        f"🎯 Broadcasting to: {target_text}\n\n"
        "Now send your message (text, photo, or document):\n\n"
        "Use /cancel to stop.",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardMarkup([["❌ Cancel Broadcast"]], resize_keyboard=True)
    )
    return BROADCAST_MESSAGE

async def send_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel Broadcast":
        await cancel(update, context)
        return ConversationHandler.END
    
    if not context.user_data.get('broadcast_target'):
        current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
        await update.message.reply_text(
            f"Studybot, [{current_time}]\n❌ Please choose broadcast target first.",
            reply_markup=admin_menu
        )
        return ConversationHandler.END
    
    target = context.user_data['broadcast_target']
    
    try:
        if target == "📢 All Users":
            database.db.cur.execute("SELECT user_id FROM users WHERE user_id != ?", (ADMIN_ID,))
            target_text = "all users"
        elif target == "💎 Premium Users":
            database.db.cur.execute("SELECT user_id FROM users WHERE premium = 1 AND user_id != ?", (ADMIN_ID,))
            target_text = "premium users"
        elif target == "🎯 Active This Week":
            database.db.cur.execute("""
                SELECT user_id FROM users 
                WHERE last_active >= datetime('now', '-7 days') 
                AND user_id != ?
            """, (ADMIN_ID,))
            target_text = "users active this week"
        else:
            current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
            await update.message.reply_text(
                f"Studybot, [{current_time}]\n❌ Invalid target.",
                reply_markup=admin_menu
            )
            return ConversationHandler.END
        
        users_result = database.db.cur.fetchall()
        users = [row['user_id'] for row in users_result]
        
        logger.info(f"Broadcast target: {target}, Users found: {len(users)}")
        
        if not users:
            current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
            await update.message.reply_text(
                f"Studybot, [{current_time}]\n"
                f"❌ No {target_text} found in database.\n\n"
                f"Make sure users have started the bot with /start",
                reply_markup=admin_menu
            )
            context.user_data.clear()
            return ConversationHandler.END
        
    except Exception as e:
        logger.error(f"Database error in broadcast: {e}")
        current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
        await update.message.reply_text(
            f"Studybot, [{current_time}]\n"
            f"❌ Database error: {str(e)}\n\n"
            "Please try again or contact developer.",
            reply_markup=admin_menu
        )
        context.user_data.clear()
        return ConversationHandler.END
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    sending_msg = await update.message.reply_text(
        f"Studybot, [{current_time}]\n"
        f"📤 Sending broadcast to {len(users)} {target_text}...\n\n"
        "⏳ This may take a few minutes...",
        reply_markup=ReplyKeyboardMarkup([["⏳ Broadcasting..."]], resize_keyboard=True)
    )
    
    success_count = 0
    fail_count = 0
    message = update.message
    
    for i, user_id in enumerate(users):
        try:
            if message.text and message.text != "⏳ Broadcasting...":
                await context.bot.send_message(user_id, f"Studybot, [{current_time}]\n{message.text}")
            elif message.photo:
                await context.bot.send_photo(user_id, message.photo[-1].file_id, caption=f"Studybot, [{current_time}]\n{message.caption or ''}")
            elif message.document:
                await context.bot.send_document(user_id, message.document.file_id, caption=f"Studybot, [{current_time}]\n{message.caption or ''}")
            
            success_count += 1
            if (i + 1) % 10 == 0:
                try:
                    await sending_msg.edit_text(
                        f"Studybot, [{current_time}]\n"
                        f"📤 Sending... {i+1}/{len(users)}\n"
                        f"✅ {success_count} sent | ❌ {fail_count} failed"
                    )
                except:
                    pass
            
            time.sleep(0.2)
                
        except Exception as e:
            logger.error(f"Failed to send to {user_id}: {e}")
            fail_count += 1
            time.sleep(0.5)
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    report = (
        f"Studybot, [{current_time}]\n"
        f"📊 *Broadcast Complete!*\n\n"
        f"🎯 Target: {target_text}\n"
        f"✅ Successfully sent: {success_count}\n"
        f"❌ Failed: {fail_count}\n"
        f"📨 Total users: {len(users)}"
    )
    
    await update.message.reply_text(report, parse_mode="Markdown", reply_markup=admin_menu)
    context.user_data.clear()
    return ConversationHandler.END

# ---------- LEADERBOARDS ----------

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    database.db.cur.execute("SELECT username, points FROM users ORDER BY points DESC LIMIT 10")
    users = database.db.cur.fetchall()
    
    if not users:
        await update.message.reply_text("❌ No users yet.")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = f"Studybot, [{current_time}]\n🏆 *Leaderboard*\n\n"
    for i, user in enumerate(users):
        name = f"@{user['username']}" if user['username'] else f"User"
        text += f"{i+1}. {name} - {user['points']} pts\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def weekly_leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    weekly_top = database.get_weekly_leaderboard(10)
    
    if not weekly_top:
        await update.message.reply_text("📊 No points this week yet!")
        return
    
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    text = f"Studybot, [{current_time}]\n📊 *Weekly Ranking*\n\n"
    for i, user in enumerate(weekly_top):
        name = user['username'] or user['first_name'] or f"User{user['user_id']}"
        text += f"{i+1}. {name} - {user['weekly_points']} pts\n"
    
    text += f"\n🎯 {len(weekly_top)} users competing!"
    await update.message.reply_text(text, parse_mode="Markdown")

# ---------- CANCEL HANDLER ----------

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    current_time = datetime.now().strftime("%d-%m-%Y %H:%M")
    await update.message.reply_text(f"Studybot, [{current_time}]\n✅ Operation cancelled.", reply_markup=menu)
    return ConversationHandler.END

# ---------- BUTTON HANDLERS ----------

async def handle_menu_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "📚 Upload Notes":
        await upload_notes(update, context)
    elif text == "🔍 Find Notes":
        await find_notes(update, context)
    elif text == "🤖 AI Study Help":
        await ai_study_help(update, context)
    elif text == "💎 Buy Premium":
        await buy_premium(update, context)
    elif text == "👤 Profile":
        await profile(update, context)
    elif text == "📞 Contact Admin":
        await contact_admin(update, context)
    elif text == "🔙 Main Menu":
        await start(update, context)
    elif text == "📊 Bot Stats":
        await bot_stats(update, context)
    elif text == "👥 User Management":
        await premium_list(update, context)
    elif text == "📢 Broadcast":
        await broadcast_start(update, context)
    elif text in ["📢 All Users", "💎 Premium Users", "🎯 Active This Week"]:
        await handle_broadcast_choice(update, context)
    elif text == "❌ Cancel Broadcast":
        await cancel(update, context)

# ---------- CONVERSATION HANDLERS ----------

upload_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^📚 Upload Notes$"), upload_notes), CommandHandler("upload", upload_notes)],
    states={
        UPLOAD_FILE: [MessageHandler(filters.Document.ALL, handle_file)],
        UPLOAD_METADATA: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_metadata)],
    },
    fallbacks=[CommandHandler("cancel", cancel)]
)

search_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^🔍 Find Notes$"), find_notes), CommandHandler("search", find_notes)],
    states={SEARCH_MODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, search_notes)]},
    fallbacks=[CommandHandler("cancel", cancel)]
)

ai_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^🤖 AI Study Help$"), ai_study_help), CommandHandler("ai", ai_study_help)],
    states={AI_MODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_ai_question)]},
    fallbacks=[CommandHandler("cancel", cancel)]
)

broadcast_conv = ConversationHandler(
    entry_points=[MessageHandler(filters.Regex("^📢 Broadcast$"), broadcast_start), CommandHandler("broadcast", broadcast_start)],
    states={
        BROADCAST_MESSAGE: [
            MessageHandler(
                filters.TEXT & filters.Regex("^(📢 All Users|💎 Premium Users|🎯 Active This Week)$"),
                handle_broadcast_choice
            ),
            MessageHandler(filters.TEXT | filters.PHOTO | filters.Document.ALL, send_broadcast)
        ],
    },
    fallbacks=[CommandHandler("cancel", cancel)]
)

# ---------- HANDLER REGISTRATION ----------

app.add_handler(upload_conv)
app.add_handler(search_conv)
app.add_handler(ai_conv)
app.add_handler(broadcast_conv)

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_command))
app.add_handler(CommandHandler("profile", profile))
app.add_handler(CommandHandler("contact", contact_admin))
app.add_handler(CommandHandler("browse", browse_notes))
app.add_handler(CallbackQueryHandler(browse_callback, pattern="^browse_"))
app.add_handler(CommandHandler("admin", admin_panel))
app.add_handler(CommandHandler("userslist", users_list))
app.add_handler(CommandHandler("topuploaders", top_uploaders))
app.add_handler(CommandHandler("finduser", find_user))
app.add_handler(CommandHandler("deletenote", delete_note))
app.add_handler(CommandHandler("premiumlist", premium_list))
app.add_handler(CommandHandler("setpremium", set_premium_cmd))
app.add_handler(CommandHandler("rewardtop", reward_top))
app.add_handler(CommandHandler("stats", bot_stats))
app.add_handler(CommandHandler("aistatus", check_ai_status))
app.add_handler(CommandHandler("top", leaderboard))
app.add_handler(CommandHandler("weekly", weekly_leaderboard))
app.add_handler(CommandHandler("buy", buy_premium))
app.add_handler(CommandHandler("getid", lambda u, c: u.message.reply_text(f"🆔 Your ID: `{u.message.from_user.id}`", parse_mode="Markdown")))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_buttons))
app.add_handler(MessageHandler(filters.ALL, handle_payment_message))

# ---------- RUN BOT ----------
if __name__ == "__main__":
    print("🚀 Starting StudyBot AI...")
    app.run_polling()