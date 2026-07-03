#!/usr/bin/env python3
"""
SAND Marketplace Bot - UPDATED FINAL VERSION
=============================================
Install:
    pip install "python-telegram-bot[job-queue]"

Run:
    python sand_bot_final.py

Setup:
1. Replace BOT_TOKEN with your token from @BotFather
2. Replace CHANNEL_ID with your @SandMarketPlace numeric ID
3. Replace ADMIN_ID with your admin group ID
4. Replace BOT_USERNAME with your bot's username without @
5. Add your Telegram user ID to ADMIN_USER_IDS
"""

import json
import logging
import os

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    ConversationHandler,
    filters,
)

# ── Config ────────────────────────────────────────────────────────────────────
BOT_TOKEN      = "8727702596:AAGFZ6aaq1MR-slcgKTetrYL2VyFO9L0qe0"
CHANNEL_ID     = "@SandMarketPlace"
ADMIN_ID       = -1003761659038
BOT_USERNAME   = "sand_market_bot"
ADMIN_USER_IDS = [391597272, 6354561160, 7291359766, 379747194]  # Replace with your real admin user IDs

def _safe_json_load(path: str, default):
    """Read JSON safely — never crashes the whole bot on a corrupt file."""
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error("Corrupt or unreadable file %s: %s — using default", path, e)
        return default


def _safe_json_save(path: str, data) -> bool:
    """Write JSON atomically — avoids half-written/corrupt files."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError as e:
        logger.error("Failed to save file %s: %s", path, e)
        return False


# ── Counter file for SD numbers ───────────────────────────────────────────────
COUNTER_FILE = "sd_counter.json"

def get_next_sd_number() -> str:
    data  = _safe_json_load(COUNTER_FILE, {"count": 0})
    count = data.get("count", 0) + 1
    _safe_json_save(COUNTER_FILE, {"count": count})
    return f"SD{count:05d}"

# ── Pending edits storage (JSON file for persistence & multi-admin support) ────
EDITS_FILE = "pending_edits.json"

def load_edits() -> dict:
    return _safe_json_load(EDITS_FILE, {})

def save_edits(data: dict) -> None:
    _safe_json_save(EDITS_FILE, data)

def get_edit(sd_number: str) -> dict:
    return load_edits().get(sd_number)

def set_edit(sd_number: str, listing: dict) -> None:
    data = load_edits()
    data[sd_number] = listing
    save_edits(data)

def delete_edit(sd_number: str) -> None:
    data = load_edits()
    if sd_number in data:
        del data[sd_number]
        save_edits(data)

# ── Conversation States ───────────────────────────────────────────────────────
(
    CHOOSE_PLAN,
    WAIT_PHOTO,
    WAIT_ITEM_TYPE,
    WAIT_PRICE,
    WAIT_ADDRESS,
    WAIT_DESCRIPTION,
    WAIT_PHONE,
    WAIT_PLAN,
    WAIT_SCREENSHOT,
) = range(9)

(
    EDIT_FLOW,
) = range(9, 10)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ── Helper: Build caption ─────────────────────────────────────────────────────
def build_caption(data: dict) -> str:
    return (
        f"✅ የሚሸጥ {data.get('item_type', '—')}\n\n"
        f"🔘 መለያ: {data.get('sd_number', '—')}\n"
        f"🔘 ምርጫ: {data.get('plan', '—')}\n"
        f"🔘 የዕቃው አይነት: {data.get('item_type', '—')}\n"
        f"🔘 ዋጋ: {data.get('price', '—')} ብር\n"
        f"🔘 አድራሻ: {data.get('address', '—')}\n"
        f"🔘 መግለጫ: {data.get('description', '—')}\n"
        f"🔘 ስልክ ቁጥር: {data.get('phone', '—')}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🔘 ሻጭ: {data.get('seller_name', '—')}"
    )


# ── STEP 1: /start ────────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    keyboard = [
        [InlineKeyboardButton("📦 እቃ ለመሸጥ ይህንን ይጫኑ", callback_data="sell")],
    ]
    text = (
        "👋 እንኳን ደህና መጡ!\n\n"
        "✏️ መረጃውን በአማርኛ ፊደል ይጻፉ።\n\n"
        "❌ ሞባይልና ላፕቶፕ አንሸጥም።\n"
        "❌ በአንድ ጊዜ አንድ ዕቃ ብቻ ይላኩ።\n\n"
        "ዕቃዎን ለመሸጥ ከታች ያለውን ቁልፍ ይጫኑ።"
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        query = update.callback_query
        await query.answer()
        await query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return CHOOSE_PLAN


# ── Help menu — shown from main page or final message ─────────────────────────
async def show_help_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    keyboard = [
        [InlineKeyboardButton("📞 ስልክ", url="tel:0924556595")],
        [InlineKeyboardButton("💬 ቴሌግራም", url="https://t.me/Yeab_2020")],
        [InlineKeyboardButton("🔙 ተመለስ", callback_data="restart")],
    ]
    await query.message.reply_text(
        "እርዳታ ለማግኘት ከታች ካሉት አንዱን ይምረጡ፦",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
    return CHOOSE_PLAN


# ── STEP 1b: Ask for photo ────────────────────────────────────────────────────
async def ask_for_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "📸 የዕቃውን ፎቶ ወይም አጭር ቪዲዮ ይላኩልን።\n\n⬇️"
    )
    return WAIT_PHOTO


# ── STEP 2: Receive Photo ─────────────────────────────────────────────────────
async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.photo:
        context.user_data["item_media"] = ("photo", update.message.photo[-1].file_id)
    elif update.message.video:
        context.user_data["item_media"] = ("video", update.message.video.file_id)
    else:
        await update.message.reply_text("❌ እባክዎ ፎቶ ወይም ቪዲዮ ይላኩ።")
        return WAIT_PHOTO

    # If the photo/video was sent WITH a caption, use it as the item type
    # answer directly instead of crashing or ignoring it.
    if update.message.caption:
        context.user_data["item_type"] = update.message.caption
        await update.message.reply_text("💰 ዋጋ ስንት ነው? (በብር)\n\n⬇️")
        return WAIT_PRICE

    await update.message.reply_text("📝 የዕቃው አይነት ምንድን ነው?\n\n⬇️")
    return WAIT_ITEM_TYPE


# ── STEP 3: Item Type ─────────────────────────────────────────────────────────
async def receive_item_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ እባክዎ የዕቃውን አይነት በትክክል ይጻፉ።\n\n⬇️")
        return WAIT_ITEM_TYPE
    if len(text) > 200:
        await update.message.reply_text("❌ በጣም ረጅም ነው። እባክዎ ያሳጥሩት (ከ200 ፊደል በታች)።\n\n⬇️")
        return WAIT_ITEM_TYPE
    context.user_data["item_type"] = text
    await update.message.reply_text("💰 ዋጋ ስንት ነው? (በብር)\n\n⬇️")
    return WAIT_PRICE


# ── STEP 4: Price ─────────────────────────────────────────────────────────────
async def receive_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    import re
    raw = update.message.text.strip()
    # Strip invisible characters some mobile keyboards inject (zero-width
    # space, RTL/LTR marks, etc.) — otherwise valid numbers like "65558"
    # can silently fail .isdigit() with no visible difference to the user.
    cleaned     = re.sub(r"[\u200b\u200c\u200d\u200e\u200f\ufeff]", "", raw)
    digits_only = cleaned.replace(",", "").replace(" ", "")
    if not digits_only.isdigit():
        await update.message.reply_text("❌ ዋጋውን በቁጥር ብቻ ይጻፉ። (ለምሳሌ፦ 1500)\n\n⬇️")
        return WAIT_PRICE
    context.user_data["price"] = digits_only
    await update.message.reply_text("📍 አድራሻ ይጻፉ።\n\n⬇️")
    return WAIT_ADDRESS


# ── STEP 5: Address ───────────────────────────────────────────────────────────
async def receive_address(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ እባክዎ አድራሻዎን በትክክል ይጻፉ።\n\n⬇️")
        return WAIT_ADDRESS
    if len(text) > 200:
        await update.message.reply_text("❌ በጣም ረጅም ነው። እባክዎ ያሳጥሩት (ከ200 ፊደል በታች)።\n\n⬇️")
        return WAIT_ADDRESS
    context.user_data["address"] = text
    await update.message.reply_text(
        "📋 መግለጫ ይጻፉ።\n"
        "(ለምሳሌ፦ ቀለም፣ መጠን፣ ሁኔታ፣ ብራንድ፣ እድሜ)\n\n⬇️"
    )
    return WAIT_DESCRIPTION


# ── STEP 6: Description ───────────────────────────────────────────────────────
async def receive_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ እባክዎ መግለጫውን በትክክል ይጻፉ።\n\n⬇️")
        return WAIT_DESCRIPTION
    # Telegram photo/video captions are capped at 1024 chars total — leave
    # plenty of room for the rest of the caption template around this field.
    if len(text) > 300:
        await update.message.reply_text("❌ በጣም ረጅም ነው። እባክዎ ያሳጥሩት (ከ300 ፊደል በታች)።\n\n⬇️")
        return WAIT_DESCRIPTION
    context.user_data["description"] = text
    await update.message.reply_text("📞 የሻጭ ስልክ ቁጥር ይጻፉ።\n\n⬇️")
    return WAIT_PHONE


# ── STEP 7: Phone → Ask Plan ──────────────────────────────────────────────────
async def receive_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    import re
    raw = update.message.text.strip()
    cleaned     = re.sub(r"[\u200b\u200c\u200d\u200e\u200f\ufeff]", "", raw)
    digits_only = cleaned.replace(" ", "").replace("-", "").replace("+", "")
    if not digits_only.isdigit() or len(digits_only) < 9:
        await update.message.reply_text("❌ ስልክ ቁጥሩን በትክክል ይጻፉ። (ለምሳሌ፦ 0911223344)\n\n⬇️")
        return WAIT_PHONE
    context.user_data["phone"] = digits_only
    message = (
        "እባክዎ የሚፈልጉትን ምርጫ ይምረጡ፦\n\n"
        "1⃣ 20% ኮሚሽን ከሻጭ እናስከፍላለን\n"
        "ወይም\n"
        "2⃣ ከገዢ ደንበኛችን ጋር በመስማማት ኮሚሽኑ ቀርቶ "
        "በሚሸጠው ዕቃ ላይ ዋጋ ጨምረን መሸጥ"
    )
    keyboard = [
        [InlineKeyboardButton("ምርጫ 1", callback_data="plan_1")],
        [InlineKeyboardButton("ምርጫ 2", callback_data="plan_2")],
    ]
    await update.message.reply_text(message, reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_PLAN


# ── STEP 8: Plan → Payment Info ───────────────────────────────────────────────
async def receive_plan(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    # Plan 2 — no commission, no payment needed. Skip straight to admin.
    if query.data == "plan_2":
        context.user_data["plan"] = "ምርጫ 2"
        await query.edit_message_text("✅ መረጃዎ እየተላከ ነው...")
        return await finalize_listing(update, context)

    # Plan 1 — 20% commission, requires payment screenshot first
    context.user_data["plan"] = "ምርጫ 1"
    message = (
        "💳 አካውንት ቁጥር\n\n"
        "🔘 0912613663 .............. Telebirr\n"
        "🔘 1000072391946 .......... CBE\n\n"
        "ያስገቡበትን ስክሪን ሻት ይላኩልን ፤ ዕቃውን እንለቅሎታለን"
    )
    keyboard = [[InlineKeyboardButton("ቀጣይ ➡️", callback_data="next_to_screenshot")]]
    await query.edit_message_text(message, reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_SCREENSHOT


# ── STEP 9: Prompt Screenshot ─────────────────────────────────────────────────
async def prompt_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "📤 ክፍያ ስክሪን ሻት\n\n"
        "እባክዎ የባንክ ወይም የቴሌብር ክፍያ ስክሪን ሻቱን ይላኩልን።\n\n⬇️"
    )
    return WAIT_SCREENSHOT


# ── Shared: Build listing + send to admin (used by both plans) ────────────────
async def finalize_listing(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Builds the listing from collected data and sends it to the admin group.
    Works whether triggered by a callback (Plan 2) or a message (Plan 1, after
    screenshot)."""
    user      = update.effective_user
    sd_number = get_next_sd_number()

    listing = {
        "sd_number":       sd_number,
        "plan":            context.user_data.get("plan", "—"),
        "item_type":       context.user_data.get("item_type", "—"),
        "price":           context.user_data.get("price", "—"),
        "address":         context.user_data.get("address", "—"),
        "description":     context.user_data.get("description", "—"),
        "phone":           context.user_data.get("phone", "—"),
        "seller_name":     user.full_name,
        "seller_username": user.username,
        "seller_id":       user.id,
        "item_media":      context.user_data.get("item_media"),
        "screenshot":      context.user_data.get("screenshot"),
    }

    set_edit(sd_number, listing)
    caption = build_caption(listing)

    admin_keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✏️ አርትዕ",  callback_data=f"edit_{sd_number}"),
        InlineKeyboardButton("✅ ይቀበሉ", callback_data=f"approve_{sd_number}"),
    ]])

    reply_target = update.message if update.message else update.callback_query.message

    sent_to_admin = False
    try:
        if listing["screenshot"]:
            await context.bot.send_photo(
                chat_id=ADMIN_ID,
                photo=listing["screenshot"],
                caption="🧾 የክፍያ ስክሪን ሻት",
            )

        media = listing["item_media"]
        if media:
            media_type, file_id = media
            if media_type == "photo":
                await context.bot.send_photo(
                    chat_id=ADMIN_ID, photo=file_id,
                    caption=caption, reply_markup=admin_keyboard,
                )
            else:
                await context.bot.send_video(
                    chat_id=ADMIN_ID, video=file_id,
                    caption=caption, reply_markup=admin_keyboard,
                )
        else:
            await context.bot.send_message(
                chat_id=ADMIN_ID, text=caption, reply_markup=admin_keyboard,
            )
        sent_to_admin = True

    except Exception as e:
        logger.error("Failed to send to admin: %s", e)

    # Confirmation to the customer is sent independently of the admin send,
    # so a hiccup in one never falsely reports failure for the other.
    try:
        if sent_to_admin:
            final_keyboard = [
                [InlineKeyboardButton("🔄 እንደገና ይጀምሩ", callback_data="restart")],
            ]
            await reply_target.reply_text(
                "✅ መረጃዎ ደርሷል! በቅርብ ጊዜ እናነጋግርዎታለን። 🎉\n\n"
                "ሌላ ዕቃ መሸጥ ይፈልጋሉ?",
                reply_markup=InlineKeyboardMarkup(final_keyboard),
            )
        else:
            await reply_target.reply_text("❌ መረጃ መላክ አልተቻለም። እባክዎ ቆየት ብለው እንደገና ይሞክሩ።")
    except Exception as e:
        logger.error("Failed to send confirmation to customer: %s", e)

    context.user_data.clear()
    return CHOOSE_PLAN


# ── STEP 10: Receive Screenshot (Plan 1 only) → Finalize ──────────────────────
async def receive_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.photo:
        context.user_data["screenshot"] = update.message.photo[-1].file_id
    elif update.message.document and update.message.document.mime_type and \
            update.message.document.mime_type.startswith("image/"):
        context.user_data["screenshot"] = update.message.document.file_id
    else:
        await update.message.reply_text("❌ እባክዎ ስክሪን ሻቱን እንደ ፎቶ ይላኩልን። ሌላ ፋይል አይቀበልም።")
        return WAIT_SCREENSHOT

    return await finalize_listing(update, context)


# ── ADMIN: Edit ───────────────────────────────────────────────────────────────
# ── ADMIN: Guided Edit Flow (Next / Previous / Finish) ───────────────────────
# Field order walked through during editing
EDIT_FIELDS = [
    ("item_type",   "📝 የዕቃው አይነት"),
    ("price",       "💰 ዋጋ"),
    ("address",     "📍 አድራሻ"),
    ("description", "📋 መግለጫ"),
    ("phone",       "📞 ስልክ ቁጥር"),
]


def _edit_session_key(admin_id: int, sd_number: str) -> str:
    return f"{admin_id}:{sd_number}"


def _build_edit_prompt(sd_number: str, step: int, value: str) -> tuple[str, InlineKeyboardMarkup]:
    """Builds the message + Next/Previous/Finish keyboard for the current step."""
    field_key, field_label = EDIT_FIELDS[step]
    total = len(EDIT_FIELDS)

    text = (
        f"✏️ {sd_number} — ({step + 1}/{total})\n\n"
        f"{field_label}:\n"
        f"💬 አሁን ያለው: {value or '—'}\n\n"
        f"አዲሱን እሴት ይጻፉ ወይም ካልቀየሩ ቀጥሉ።"
    )

    nav_row = []
    if step > 0:
        nav_row.append(InlineKeyboardButton("⬅️ ቀዳሚ", callback_data=f"editnav_prev_{sd_number}"))
    if step < total - 1:
        nav_row.append(InlineKeyboardButton("➡️ ቀጣይ", callback_data=f"editnav_next_{sd_number}"))

    keyboard_rows = [nav_row] if nav_row else []
    keyboard_rows.append([InlineKeyboardButton("✅ ጨርስ", callback_data=f"editnav_finish_{sd_number}")])
    keyboard_rows.append([InlineKeyboardButton("❌ ይቅር", callback_data=f"editnav_cancel_{sd_number}")])

    return text, InlineKeyboardMarkup(keyboard_rows)


async def admin_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point — tapping ✏️ አርትዕ on a listing in the admin group."""
    query = update.callback_query
    if update.effective_user.id not in ADMIN_USER_IDS:
        await query.answer("❌ እርስዎ አድሚን አይደሉም።", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    sd_number = query.data.replace("edit_", "")
    admin_id  = update.effective_user.id

    listing = get_edit(sd_number)
    if not listing:
        await context.bot.send_message(
            chat_id=admin_id,
            text="❌ ይህ ዝርዝር አልተገኘም። ሌላ አድሚን አስቀድሞ ሊቀበለው ይችላል።",
        )
        return ConversationHandler.END

    # Store edit progress under a key isolated to THIS admin + THIS listing,
    # so two admins editing different (or even the same) listing at the same
    # time never overwrite each other's in-progress session.
    session_key = _edit_session_key(admin_id, sd_number)
    context.bot_data.setdefault("edit_sessions", {})[session_key] = {
        "sd_number": sd_number,
        "step":      0,
        # Always re-read fresh data — works correctly even if this is a
        # second/third edit pass on the same listing.
        "data":      dict(listing),
    }
    context.user_data["active_edit_session"] = session_key

    field_key, _ = EDIT_FIELDS[0]
    text, kb = _build_edit_prompt(sd_number, 0, listing.get(field_key, ""))
    await context.bot.send_message(chat_id=admin_id, text=text, reply_markup=kb)
    return EDIT_FLOW


async def admin_edit_nav(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles ➡️ ቀጣይ / ⬅️ ቀዳሚ / ✅ ጨርስ / ❌ ይቅር."""
    query   = update.callback_query
    await query.answer()
    admin_id = update.effective_user.id

    # callback_data format: editnav_<action>_<sd_number>
    _, action, sd_number = query.data.split("_", 2)
    session_key = _edit_session_key(admin_id, sd_number)
    sessions    = context.bot_data.get("edit_sessions", {})
    session     = sessions.get(session_key)

    if not session:
        # Session expired/missing (e.g. bot restarted) — never crash, just
        # tell the admin to start over.
        await query.edit_message_text("⚠️ ይህ የአርትዕ ክፍለ ጊዜ አልቋል። እንደገና ✏️ አርትዕ ይጫኑ።")
        context.user_data.pop("active_edit_session", None)
        return ConversationHandler.END

    if action == "cancel":
        sessions.pop(session_key, None)
        context.user_data.pop("active_edit_session", None)
        await query.edit_message_text("❌ አርትዕ ተቋርጧል።")
        return ConversationHandler.END

    if action == "finish":
        listing = session["data"]
        set_edit(sd_number, listing)
        caption = build_caption(listing)
        sessions.pop(session_key, None)
        context.user_data.pop("active_edit_session", None)

        admin_keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✏️ አርትዕ ቀጥል", callback_data=f"edit_{sd_number}"),
            InlineKeyboardButton("✅ ይቀበሉ",      callback_data=f"approve_{sd_number}"),
        ]])
        await query.edit_message_text(f"✅ ተስተካክሏል!\n\n{caption}", reply_markup=admin_keyboard)
        return ConversationHandler.END

    if action == "next":
        session["step"] = min(session["step"] + 1, len(EDIT_FIELDS) - 1)
    elif action == "prev":
        session["step"] = max(session["step"] - 1, 0)

    field_key, _ = EDIT_FIELDS[session["step"]]
    text, kb = _build_edit_prompt(sd_number, session["step"], session["data"].get(field_key, ""))
    await query.edit_message_text(text, reply_markup=kb)
    return EDIT_FLOW


async def admin_edit_receive_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles a typed replacement value for whichever field is currently shown."""
    admin_id    = update.effective_user.id
    session_key = context.user_data.get("active_edit_session")
    sessions    = context.bot_data.get("edit_sessions", {})
    session     = sessions.get(session_key) if session_key else None

    if not session:
        await update.message.reply_text("⚠️ ይህ የአርትዕ ክፍለ ጊዜ አልቋል። እንደገና ✏️ አርትዕ ይጫኑ።")
        return ConversationHandler.END

    sd_number       = session["sd_number"]
    field_key, _    = EDIT_FIELDS[session["step"]]
    new_value       = update.message.text.strip()

    if not new_value:
        await update.message.reply_text("❌ እባክዎ ባዶ ያልሆነ እሴት ይጻፉ።\n\n⬇️")
        return EDIT_FLOW

    session["data"][field_key] = new_value

    # Auto-advance to next field after a successful edit (or stay on last
    # field if this was the final one — admin can tap ✅ ጨርስ).
    if session["step"] < len(EDIT_FIELDS) - 1:
        session["step"] += 1

    next_field_key, _ = EDIT_FIELDS[session["step"]]
    text, kb = _build_edit_prompt(sd_number, session["step"], session["data"].get(next_field_key, ""))
    await update.message.reply_text(text, reply_markup=kb)
    return EDIT_FLOW


# ── ADMIN: Approve → Post to Channel ─────────────────────────────────────────
async def admin_approve(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if update.effective_user.id not in ADMIN_USER_IDS:
        await query.answer("❌ እርስዎ አድሚን አይደሉም።", show_alert=True)
        return
    await query.answer()

    sd_number = query.data.replace("approve_", "")
    listing = get_edit(sd_number)
    if not listing:
        await query.message.reply_text("❌ ይህ ዝርዝር አልተገኘም።")
        return
    caption = build_caption(listing)

    channel_keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 እቃ ለመሸጥ ይህንን ይጫኑ", url=f"https://t.me/{BOT_USERNAME}?start=sell")],
        [InlineKeyboardButton("እርዳታ ለማግኘት", url="https://t.me/Yeab_2020")],
    ])

    try:
        media = listing["item_media"]
        if media:
            media_type, file_id = media
            if media_type == "photo":
                await context.bot.send_photo(
                    chat_id=CHANNEL_ID, photo=file_id,
                    caption=caption, reply_markup=channel_keyboard,
                )
            else:
                await context.bot.send_video(
                    chat_id=CHANNEL_ID, video=file_id,
                    caption=caption, reply_markup=channel_keyboard,
                )
        else:
            await context.bot.send_message(
                chat_id=CHANNEL_ID, text=caption, reply_markup=channel_keyboard,
            )

        await query.message.reply_text(f"✅ {sd_number} ወደ ቻናሉ ተልኳል!")
        delete_edit(sd_number)

    except Exception as e:
        logger.error("Failed to post to channel: %s", e)
        await query.message.reply_text("❌ ወደ ቻናሉ መላክ አልተቻለም።")


# ── Cancel ────────────────────────────────────────────────────────────────────
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("❌ ተሰርዟል። እንደገና ለመጀመር /start ይጫኑ።")
    return ConversationHandler.END


# ── Fallback for unexpected message types ─────────────────────────────────────
async def unexpected_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Catches photos/videos/stickers/documents sent when the bot expects plain
    text, so nothing is silently dropped and the customer always gets guidance."""
    await update.message.reply_text("❌ እባክዎ ጽሑፍ (ጽሑፍ መልስ) ብቻ ይጻፉ።\n\n⬇️")
    return None  # ConversationHandler keeps current state automatically


async def unexpected_photo_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Catches text/stickers/etc sent when the bot expects a photo or video."""
    await update.message.reply_text("❌ እባክዎ ፎቶ ወይም ቪዲዮ ይላኩ።\n\n⬇️")
    return None


async def unexpected_screenshot_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Catches anything that isn't a photo at the screenshot step — including
    documents (uncompressed images), which Telegram does NOT classify as
    filters.PHOTO."""
    await update.message.reply_text(
        "❌ እባክዎ ስክሪን ሻቱን እንደ ፎቶ (ያልተጨመቀ ሰነድ ሳይሆን) ይላኩልን።\n\n⬇️"
    )
    return None


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    seller_conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(start, pattern="^restart$"),
        ],
        allow_reentry=True,
        states={
            CHOOSE_PLAN:     [
                CallbackQueryHandler(ask_for_photo, pattern="^sell$"),
                CallbackQueryHandler(start, pattern="^restart$"),
                CallbackQueryHandler(show_help_menu, pattern="^help_menu$"),
            ],
            WAIT_PHOTO:      [
                MessageHandler(filters.PHOTO | filters.VIDEO, receive_photo),
                MessageHandler(~filters.COMMAND, unexpected_photo_input),
            ],
            WAIT_ITEM_TYPE:  [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_item_type),
                MessageHandler(~filters.COMMAND & ~filters.TEXT, unexpected_text_input),
            ],
            WAIT_PRICE:      [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_price),
                MessageHandler(~filters.COMMAND & ~filters.TEXT, unexpected_text_input),
            ],
            WAIT_ADDRESS:    [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_address),
                MessageHandler(~filters.COMMAND & ~filters.TEXT, unexpected_text_input),
            ],
            WAIT_DESCRIPTION:[
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_description),
                MessageHandler(~filters.COMMAND & ~filters.TEXT, unexpected_text_input),
            ],
            WAIT_PHONE:      [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_phone),
                MessageHandler(~filters.COMMAND & ~filters.TEXT, unexpected_text_input),
            ],
            WAIT_PLAN:       [CallbackQueryHandler(receive_plan, pattern="^plan_[12]$")],
            WAIT_SCREENSHOT: [
                CallbackQueryHandler(prompt_screenshot, pattern="^next_to_screenshot$"),
                MessageHandler(filters.PHOTO | filters.Document.IMAGE, receive_screenshot),
                MessageHandler(~filters.COMMAND, unexpected_screenshot_input),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    edit_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_edit, pattern="^edit_SD")],
        states={
            EDIT_FLOW: [
                CallbackQueryHandler(admin_edit_nav, pattern="^editnav_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_edit_receive_value),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_chat=False,
        per_user=True,
        allow_reentry=True,
    )

    app.add_handler(CallbackQueryHandler(admin_approve, pattern="^approve_SD"))
    app.add_handler(CallbackQueryHandler(show_help_menu, pattern="^help_menu$"))
    app.add_handler(edit_conv)
    app.add_handler(seller_conv)

    logger.info("Bot is running... Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
