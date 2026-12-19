import asyncio
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from plustik import Client
from plustik.objects.inputfile import InputFile
from plustik.objects.inlinekeyboardmarkup import InlineKeyboardMarkup

load_dotenv()

TOKEN = os.getenv("SPLUS_BOT_TOKEN", "").strip()
if not TOKEN:
    raise RuntimeError(
        "SPLUS_BOT_TOKEN is missing. Set it as an environment secret; "
        "never put a real token in this repository."
    )

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("bilgari-smart-bot")

bot = Client(TOKEN)


# Minimal usage registry: account ID, public display name, username and timestamps only.
USERS_PATH = Path(os.getenv("USERS_DB_PATH", str(Path(__file__).with_name("users.json"))))
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "15560816").strip()

def record_user(event):
    sender = getattr(event, "from_user", None) or getattr(event, "sender", None) or getattr(event, "user", None)
    if sender is None:
        return None
    uid = getattr(sender, "id", None) or getattr(sender, "user_id", None)
    if uid is None:
        return None
    uid = str(uid)
    try:
        records = json.loads(USERS_PATH.read_text(encoding="utf-8")) if USERS_PATH.exists() else {}
    except (OSError, json.JSONDecodeError):
        records = {}
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    old = records.get(uid, {})
    records[uid] = {
        "user_id": uid,
        "name": " ".join(x for x in [getattr(sender, "first_name", None), getattr(sender, "last_name", None)] if x) or getattr(sender, "name", "") or "",
        "username": getattr(sender, "username", "") or "",
        "first_seen": old.get("first_seen", now),
        "last_seen": now,
        "interactions": old.get("interactions", 0) + 1,
    }
    try:
        USERS_PATH.parent.mkdir(parents=True, exist_ok=True)
        USERS_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        log.exception("Unable to persist usage registry")
    return uid

def usage_report():
    try:
        records = json.loads(USERS_PATH.read_text(encoding="utf-8")) if USERS_PATH.exists() else {}
    except (OSError, json.JSONDecodeError):
        records = {}
    rows = sorted(records.values(), key=lambda x: x.get("last_seen", ""), reverse=True)
    lines = [f"📊 کاربران ثبت‌شده: {len(rows)}", ""]
    for i, row in enumerate(rows[:40], 1):
        lines.append(f"{i}. {row.get('name') or 'بدون نام'}  @{row.get('username') or 'ندارد'}")
        lines.append(f"شناسه: {row['user_id']} | دفعات تعامل: {row.get('interactions', 0)}")
        lines.append(f"آخرین استفاده: {row.get('last_seen', '-')}")
    if len(rows) > 40:
        lines.append("فقط ۴۰ کاربر اخیر نمایش داده شدند.")
    return "\n".join(lines)

DATA_PATH = Path(__file__).with_name("course_notes.json")
with DATA_PATH.open("r", encoding="utf-8") as file:
    COURSE = json.load(file)

LESSONS = COURSE.get("lessons", [])

WELCOME = """🎓 بیگلری مقدم (هوشمند)
دستیار آموزشی نقشه‌کشی و معماری

برای شروع، یکی از گزینه‌های زیر را لمس کن.
می‌توانی سؤال درسی‌ات را هم به‌صورت پیام بنویسی."""

def normalize(value: str) -> str:
    return (
        (value or "").strip()
        .replace("ي", "ی")
        .replace("ك", "ک")
        .replace("\u200c", "")
        .lower()
    )

def main_keyboard():
    keyboard = InlineKeyboardMarkup()
    buttons = [
        ("📐 مبانی نقشه‌کشی معماری", "cat:architecture"),
        ("📏 رسم فنی ساختمان", "cat:technical"),
        ("🖥️ آموزش اتوکد", "autocad"),
        ("✏️ تمرین‌های ترسیمی", "practice"),
        ("📝 آزمون و پرسش", "quiz"),
        ("📚 فهرست ۲۷ سرفصل", "all_lessons"),
    ]
    for index, (label, data) in enumerate(buttons):
        if index and index % 2 == 0:
            keyboard.add_row()
        keyboard.add_button(label, callback_data=data)
    return keyboard

def lesson_keyboard(category):
    if category == "architecture":
        ids = {"materials_walls", "materials", "wall_drawing", "plans", "plan_types", "stairs", "architectural_sections", "elevations", "roof_site", "roof_slope", "site_plan"}
        heading = "📐 مبانی نقشه‌کشی معماری"
    elif category == "technical":
        ids = {"map_basics", "tools", "lines", "geometry", "surfaces", "solids", "scale", "dimensioning", "image_formation", "projections", "orthographic", "sections_technical", "parallel_images", "axonometric", "oblique", "inking"}
        heading = "📏 رسم فنی ساختمان"
    else:
        ids = {lesson["id"] for lesson in LESSONS}
        heading = "📚 همه درس‌ها"
    selected = [lesson for lesson in LESSONS if lesson.get("id") in ids]
    keyboard = InlineKeyboardMarkup()
    for index, lesson in enumerate(selected):
        if index and index % 2 == 0:
            keyboard.add_row()
        keyboard.add_button("📘 " + lesson["title"], callback_data="lesson:" + lesson["id"])
    keyboard.add_row()
    keyboard.add_button("⬅️ بازگشت به منوی اصلی", callback_data="home")
    return heading + "\nدرس موردنظر را انتخاب کن:", keyboard

def lesson_list() -> str:
    lines = ["فهرست درس‌های آماده بر اساس دو کتاب درسی:"]
    for index, lesson in enumerate(LESSONS, 1):
        lines.append(f"{index}) {lesson['title']}")
    lines.append("\nبرای انتخاب آسان‌تر، از دکمه‌های منو استفاده کن.")
    return "\n".join(lines)

def lesson_actions_keyboard(lesson_id):
    keyboard = InlineKeyboardMarkup()
    keyboard.add_button("❓ پرسش‌های درس", callback_data="questions:" + lesson_id)
    keyboard.add_button("✏️ تمرین‌های کارگاهی", callback_data="exercises:" + lesson_id)
    keyboard.add_row()
    keyboard.add_button("✅ پاسخ‌های راهنما", callback_data="answers:" + lesson_id)
    keyboard.add_button("⬅️ منوی درس‌ها", callback_data="all_lessons")
    return keyboard

def format_items(title, items, source):
    lines = [title, ""]
    for i, item in enumerate(items or [], 1):
        lines.append(f"{i}) {item}")
    lines += ["", "منبع و مبنای طراحی: " + source,
              "پرسش‌ها و تمرین‌ها برای آموزش بازنویسی شده‌اند؛ برای مشاهده شکل دقیق تمرین کتاب، به صفحه منبع مراجعه کن."]
    return "\n".join(lines)

async def send_lesson(chat_id, lesson):
    await bot.send_message(chat_id=chat_id, text=format_lesson(lesson), reply_markup=lesson_actions_keyboard(lesson["id"]))
    image_path = Path(__file__).parent / lesson.get("image_path", "")
    if lesson.get("image_path") and image_path.is_file():
        try:
            await bot.send_photo(chat_id=chat_id, photo=InputFile(str(image_path)), caption="🖼️ شکل آموزشی: " + lesson["title"])
        except Exception:
            log.exception("Could not send lesson illustration for %s", lesson["id"])
            await bot.send_message(chat_id=chat_id, text="تصویر این درس فعلاً ارسال نشد؛ متن درس و تمرین‌ها در دسترس است.")
    else:
        log.warning("Lesson illustration missing: %s", image_path)

def find_lesson(user_text: str):
    query = normalize(user_text)
    matches = []
    for lesson in LESSONS:
        for keyword in lesson.get("keywords", []):
            key = normalize(keyword)
            if key and key in query:
                matches.append((len(key), lesson))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[0][1]

def format_lesson(lesson) -> str:
    return (
        f"📘 {lesson['title']}\n\n"
        f"{lesson['text']}\n\n"
        f"منبع: {lesson['source']}\n"
        "این متن، خلاصه آموزشی و ساده‌شده برای هنرجوی پایه دهم است."
    )

PRACTICE = """تمرین نقشه‌کشی:
یک اتاق مستطیلی با اندازه واقعی ۴ در ۳ متر در مقیاس ۱:۵۰ در نظر بگیر.

۱) طول و عرض را به اندازه روی کاغذ تبدیل کن.
۲) دیوارها را ترسیم کن.
۳) یک در ورودی و یک پنجره قرار بده.
۴) نام فضا، اندازه‌ها و مقیاس را بنویس.

پاسخت را مرحله‌به‌مرحله بفرست تا بررسی کنم."""

QUIZ = """آزمون کوتاه:
۱) در مقیاس ۱:۱۰۰، طول واقعی ۵ متر روی نقشه چند سانتی‌متر می‌شود؟
۲) خط چین در نقشه‌کشی چه کاربردی دارد؟
۳) سه نمای اصلی جسم کدام‌اند؟
۴) پلان ساختمان از چه جهتی دیده می‌شود؟
۵) برای نشان دادن داخل ساختمان از چه نوع نقشه‌ای استفاده می‌کنیم؟

پاسخ‌ها را شماره‌گذاری کن و بفرست."""

@bot.on_message()
async def message_handler(message):
    sender_id = record_user(message)
    incoming = getattr(message, "text", "") or ""
    text = normalize(incoming)
    if not text:
        return

    command = text.split("@", 1)[0].strip()
    if command in ("/myid", "شناسه من"):
        await message.reply(f"شناسه شما: {sender_id or 'قابل تشخیص نبود'}")
        return
    if command in ("/users", "کاربران"):
        if not ADMIN_USER_ID or sender_id != ADMIN_USER_ID:
            await message.reply("این دستور فقط برای مدیر ربات فعال است.")
            return
        await message.reply(usage_report())
        return
    if command in ("/start", "/help", "راهنما", "منو", "شروع"):
        await message.reply(WELCOME, reply_markup=main_keyboard())
        return
    elif command in ("/lessons", "آموزش", "فهرست درس", "فهرست درس‌ها"):
        await message.reply(lesson_list(), reply_markup=main_keyboard())
        return
    elif "تمرین" in text:
        response = PRACTICE
    elif "آزمون" in text:
        response = QUIZ
    elif "سلام" in text:
        await message.reply("سلام هنرجوی عزیز! از منوی زیر درس موردنظرت را انتخاب کن.", reply_markup=main_keyboard())
        return
    else:
        lesson = find_lesson(text)
        if lesson:
            await send_lesson(message.chat.id, lesson)
            return
        else:
            response = (
                "سؤالت را دریافت کردم، اما در جزوه‌های آماده این نسخه "
                "موضوع دقیقی با این عبارت پیدا نکردم.\n\n"
                "از منوی زیر درس را انتخاب کن یا نام موضوع را واضح‌تر بنویس."
            )
    await message.reply(response, reply_markup=main_keyboard())

@bot.on_callback_query()
async def button_handler(callback):
    record_user(callback)
    data = getattr(callback, "data", "") or ""
    await callback.answer()
    if data == "home":
        await callback.reply(WELCOME, reply_markup=main_keyboard())
    elif data == "cat:architecture":
        title, keyboard = lesson_keyboard("architecture")
        await callback.reply(title, reply_markup=keyboard)
    elif data == "cat:technical":
        title, keyboard = lesson_keyboard("technical")
        await callback.reply(title, reply_markup=keyboard)
    elif data == "all_lessons":
        title, keyboard = lesson_keyboard("all")
        await callback.reply(title, reply_markup=keyboard)
    elif data.startswith("lesson:"):
        lesson_id = data.split(":", 1)[1]
        lesson = next((item for item in LESSONS if item.get("id") == lesson_id), None)
        if lesson:
            chat_id = getattr(getattr(callback, "message", None), "chat", None)
            chat_id = getattr(chat_id, "id", None)
            if chat_id is not None:
                await send_lesson(chat_id, lesson)
            else:
                await callback.reply(format_lesson(lesson), reply_markup=lesson_actions_keyboard(lesson_id))
        else:
            await callback.reply("این درس پیدا نشد. از منوی اصلی دوباره انتخاب کن.", reply_markup=main_keyboard())
    elif data.startswith("questions:") or data.startswith("exercises:") or data.startswith("answers:"):
        action, lesson_id = data.split(":", 1)
        lesson = next((item for item in LESSONS if item.get("id") == lesson_id), None)
        if not lesson:
            await callback.reply("درس پیدا نشد.", reply_markup=main_keyboard())
        elif action == "questions":
            await callback.reply(format_items("❓ پرسش‌های " + lesson["title"], lesson.get("questions"), lesson["source"]), reply_markup=lesson_actions_keyboard(lesson_id))
        elif action == "exercises":
            await callback.reply(format_items("✏️ تمرین‌های کارگاهی " + lesson["title"], lesson.get("exercises"), lesson["source"]), reply_markup=lesson_actions_keyboard(lesson_id))
        else:
            await callback.reply(format_items("✅ پاسخ‌های راهنمای " + lesson["title"], lesson.get("answers"), lesson["source"]), reply_markup=lesson_actions_keyboard(lesson_id))
    elif data == "practice":
        await callback.reply(PRACTICE, reply_markup=main_keyboard())
    elif data == "quiz":
        await callback.reply(QUIZ, reply_markup=main_keyboard())
    elif data == "autocad":
        await callback.reply(
            "🖥️ بخش آموزش اتوکد در حال آماده‌سازی محتوای مستقل است. فعلاً می‌توانی از درس‌های نقشه‌کشی و تمرین‌های ترسیمی استفاده کنی.",
            reply_markup=main_keyboard()
        )
    else:
        await callback.reply("گزینه شناخته نشد. از منوی اصلی استفاده کن.", reply_markup=main_keyboard())

if __name__ == "__main__":
    log.info("Starting Bilgari Moghadam Smart Bot")
    asyncio.run(bot.start_polling())
