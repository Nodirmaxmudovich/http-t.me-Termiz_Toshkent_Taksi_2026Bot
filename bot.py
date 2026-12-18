import asyncio
import logging
import os
import sqlite3

from datetime import datetime, timedelta, timezone

from aiohttp import web

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# =====================================
# SOZLAMALAR
# =====================================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))

DB_FILE = "taxi.db"

if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi!")

# O'zbekiston vaqti: UTC+5
UZ_TZ = timezone(timedelta(hours=5))


# =====================================
# LOG
# =====================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

# =====================================
# VAQT FUNKSIYALARI
# =====================================

def uz_time():
    return datetime.now(timezone.utc).astimezone(UZ_TZ)


def current_time():
    return uz_time().strftime("%d.%m.%Y %H:%M:%S")


# =====================================
# BOT
# =====================================

bot = Bot(token=TOKEN)

dp = Dispatcher(storage=MemoryStorage())


# =====================================
# DATABASE
# =====================================

def db():
    con = sqlite3.connect(DB_FILE, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = db()

    con.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY,
            name TEXT,
            phone TEXT,
            role TEXT DEFAULT 'passenger',
            created_at TEXT
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            direction TEXT,
            date TEXT,
            time TEXT,
            seats INTEGER,
            pickup TEXT,
            phone TEXT,
            status TEXT DEFAULT 'new',
            driver_id INTEGER,
            created_at TEXT
        )
    """)

    con.commit()
    con.close()

    logging.info("Database tayyor.")


def save_user(user_id, name, phone=None, role="passenger"):
    con = db()

    con.execute("""
        INSERT INTO users(id, name, phone, role, created_at)
        VALUES(?,?,?,?,?)

        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            phone=COALESCE(excluded.phone, users.phone),
            role=CASE
                WHEN excluded.role='driver'
                THEN 'driver'
                ELSE users.role
            END
    """, (
        user_id,
        name,
        phone,
        role,
        current_time()
    ))

    con.commit()
    con.close()


def get_drivers():
    con = db()

    rows = con.execute("""
        SELECT id, name, phone
        FROM users
        WHERE role='driver'
    """).fetchall()

    con.close()

    return rows


def create_order(data):
    con = db()

    cur = con.execute("""
        INSERT INTO orders(
            user_id,
            direction,
            date,
            time,
            seats,
            pickup,
            phone,
            created_at
        )
        VALUES(?,?,?,?,?,?,?,?)
    """, (
        data["user_id"],
        data["direction"],
        data["date"],
        data["time"],
        data["seats"],
        data["pickup"],
        data["phone"],
        current_time()
    ))

    order_id = cur.lastrowid

    con.commit()
    con.close()

    return order_id


def get_orders_count():
    con = db()

    result = con.execute(
        "SELECT COUNT(*) AS total FROM orders"
    ).fetchone()

    con.close()

    return result["total"]


# =====================================
# HOLATLAR
# =====================================

class OrderForm(StatesGroup):
    direction = State()
    date = State()
    time = State()
    seats = State()
    pickup = State()
    phone = State()


class DriverForm(StatesGroup):
    phone = State()


class SupportForm(StatesGroup):
    message = State()


# =====================================
# TUGMALAR
# =====================================

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚕 Taksi buyurtma qilish")],
            [KeyboardButton(text="👨‍✈️ Haydovchi bo‘lish")],
            [KeyboardButton(text="📞 Operator bilan bog‘lanish")]
        ],
        resize_keyboard=True
    )


def direction_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Termiz ➡️ Toshkent")],
            [KeyboardButton(text="Toshkent ➡️ Termiz")],
            [KeyboardButton(text="⬅️ Orqaga")]
        ],
        resize_keyboard=True
    )


def phone_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📱 Telefon raqamimni yuborish",
                    request_contact=True
                )
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


# =====================================
# START
# =====================================

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    save_user(
        message.from_user.id,
        message.from_user.full_name
    )

    await message.answer(
        "Assalomu alaykum! 🚕\n\n"
        "Termiz ↔ Toshkent taksi xizmatiga xush kelibsiz.\n\n"
        "Kerakli bo‘limni tanlang:",
        reply_markup=main_menu()
    )


@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "Jarayon bekor qilindi.",
        reply_markup=main_menu()
    )


# =====================================
# BUYURTMA
# =====================================

@dp.message(F.text == "🚕 Taksi buyurtma qilish")
async def order_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(OrderForm.direction)

    await message.answer(
        "🚕 Yo‘nalishni tanlang:",
        reply_markup=direction_menu()
    )


@dp.message(OrderForm.direction)
async def order_direction(message: Message, state: FSMContext):
    if message.text == "⬅️ Orqaga":
        await state.clear()
        await message.answer("Bosh menyu:", reply_markup=main_menu())
        return

    if message.text not in (
        "Termiz ➡️ Toshkent",
        "Toshkent ➡️ Termiz"
    ):
        await message.answer("Yo‘nalishni tugma orqali tanlang.")
        return

    await state.update_data(direction=message.text)
    await state.set_state(OrderForm.date)

    await message.answer(
        "📅 Safar sanasini kiriting.\nMasalan: 18.12.2026"
    )


# =====================================
# SANA
# =====================================

@dp.message(OrderForm.date)
async def order_date(message: Message, state: FSMContext):
    try:
        travel_date = datetime.strptime(
            message.text.strip(),
            "%d.%m.%Y"
        ).date()

        if travel_date < uz_time().date():
            await message.answer("O‘tgan sanani kiritish mumkin emas.")
            return

    except (ValueError, AttributeError):
        await message.answer("Sanani 18.12.2026 ko‘rinishida kiriting.")
        return

    await state.update_data(
        date=travel_date.strftime("%d.%m.%Y")
    )

    await state.set_state(OrderForm.time)

    await message.answer(
        "⏰ Safar vaqtini kiriting.\nMasalan: 08:00"
    )


# =====================================
# SAFAR VAQTI
# =====================================

@dp.message(OrderForm.time)
async def order_time(message: Message, state: FSMContext):
    try:
        travel_time = datetime.strptime(
            message.text.strip(),
            "%H:%M"
        ).time()

        data = await state.get_data()

        travel_date = datetime.strptime(
            data["date"],
            "%d.%m.%Y"
        ).date()

        travel_datetime = datetime.combine(
            travel_date,
            travel_time,
            tzinfo=UZ_TZ
        )

        if travel_datetime <= uz_time():
            await message.answer("Kelajakdagi vaqtni kiriting.")
            return

    except (ValueError, AttributeError):
        await message.answer("Vaqtni 08:00 ko‘rinishida kiriting.")
        return

    await state.update_data(
        time=travel_time.strftime("%H:%M")
    )

    await state.set_state(OrderForm.seats)

    await message.answer("👥 Nechta yo‘lovchi? (1–4)")


# =====================================
# YO'LOVCHI SONI
# =====================================

@dp.message(OrderForm.seats)
async def order_seats(message: Message, state: FSMContext):
    try:
        seats = int(message.text.strip())

        if seats < 1 or seats > 4:
            raise ValueError

    except (ValueError, AttributeError):
        await message.answer("1 dan 4 gacha son kiriting.")
        return

    await state.update_data(seats=seats)
    await state.set_state(OrderForm.pickup)

    await message.answer("📍 Qayerdan olib ketish kerak? Manzilni yozing.")


# =====================================
# MANZIL
# =====================================

@dp.message(OrderForm.pickup)
async def order_pickup(message: Message, state: FSMContext):
    if not message.text or not message.text.strip():
        await message.answer("Manzilni matn shaklida yozing.")
        return

    await state.update_data(pickup=message.text.strip())
    await state.set_state(OrderForm.phone)

    await message.answer(
        "📞 Telefon raqamingizni yuboring:",
        reply_markup=phone_keyboard()
    )


# =====================================
# BUYURTMA YAKUNLASH
# =====================================

@dp.message(OrderForm.phone, F.contact)
async def order_phone(message: Message, state: FSMContext):
    contact = message.contact

    if contact.user_id and contact.user_id != message.from_user.id:
        await message.answer("O‘zingizning telefon raqamingizni yuboring.")
        return

    phone = contact.phone_number
    data = await state.get_data()

    data.update({
        "user_id": message.from_user.id,
        "phone": phone
    })

    order_id = create_order(data)

    save_user(
        message.from_user.id,
        message.from_user.full_name,
        phone
    )

    created = current_time()

    order_text = (
        "🆕 YANGI BUYURTMA\n\n"
        f"🆔 Buyurtma: #{order_id}\n"
        f"👤 Mijoz: {message.from_user.full_name}\n"
        f"📞 Telefon: {phone}\n"
        f"🚕 Yo‘nalish: {data['direction']}\n"
        f"📅 Safar sanasi: {data['date']}\n"
        f"⏰ Safar vaqti: {data['time']}\n"
        f"👥 Yo‘lovchilar: {data['seats']} ta\n"
        f"📍 Manzil: {data['pickup']}\n"
        f"🕒 Buyurtma berilgan vaqt: {created}\n"
        "🇺🇿 Toshkent vaqti (UTC+5)"
    )

    await state.clear()

    await message.answer(
        "✅ BUYURTMANGIZ QABUL QILINDI!\n\n"
        f"🆔 Buyurtma: #{order_id}\n"
        f"🚕 Yo‘nalish: {data['direction']}\n"
        f"📅 Sana: {data['date']}\n"
        f"⏰ Safar vaqti: {data['time']}\n"
        f"👥 Yo‘lovchilar: {data['seats']} ta\n"
        f"🕒 Buyurtma vaqti: {created}\n\n"
        "Haydovchi bog‘lanishini kuting.",
        reply_markup=main_menu()
    )

    if ADMIN_ID:
        try:
            await bot.send_message(ADMIN_ID, order_text)
        except Exception:
            logging.exception("Admin xabari yuborilmadi.")

    for driver in get_drivers():
        try:
            await bot.send_message(driver["id"], order_text)
        except Exception:
            logging.exception("Haydovchiga xabar yuborilmadi.")


@dp.message(OrderForm.phone)
async def order_phone_invalid(message: Message):
    await message.answer("Telefon raqamingizni tugma orqali yuboring.")


# =====================================
# HAYDOVCHI
# =====================================

@dp.message(F.text == "👨‍✈️ Haydovchi bo‘lish")
async def driver_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(DriverForm.phone)

    await message.answer(
        "Haydovchi sifatida ro‘yxatdan o‘tish uchun telefon raqamingizni yuboring.",
        reply_markup=phone_keyboard()
    )


@dp.message(DriverForm.phone, F.contact)
async def driver_register(message: Message, state: FSMContext):
    contact = message.contact

    if contact.user_id and contact.user_id != message.from_user.id:
        await message.answer("O‘zingizning telefon raqamingizni yuboring.")
        return

    phone = contact.phone_number

    save_user(
        message.from_user.id,
        message.from_user.full_name,
        phone,
        "driver"
    )

    await state.clear()

    await message.answer(
        "✅ Haydovchi sifatida ro‘yxatdan o‘tdingiz!\n"
        "Yangi buyurtmalar sizga yuboriladi.",
        reply_markup=main_menu()
    )

    if ADMIN_ID:
        try:
            await bot.send_message(
                ADMIN_ID,
                "👨‍✈️ YANGI HAYDOVCHI\n\n"
                f"Ism: {message.from_user.full_name}\n"
                f"ID: {message.from_user.id}\n"
                f"Telefon: {phone}"
            )
        except Exception:
            logging.exception("Admin xabari yuborilmadi.")


@dp.message(DriverForm.phone)
async def driver_phone_invalid(message: Message):
    await message.answer("Telefon raqamingizni tugma orqali yuboring.")


# =====================================
# OPERATOR
# =====================================

@dp.message(F.text == "📞 Operator bilan bog‘lanish")
async def operator_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(SupportForm.message)

    await message.answer("Murojaatingizni yozib yuboring.")


@dp.message(SupportForm.message)
async def operator_message(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Xabaringizni matn shaklida yuboring.")
        return

    if not ADMIN_ID:
        await message.answer("Operator sozlanmagan.")
        await state.clear()
        return

    try:
        await bot.send_message(
            ADMIN_ID,
            "📞 MIJOZ MUROJAATI\n\n"
            f"Ism: {message.from_user.full_name}\n"
            f"ID: {message.from_user.id}\n"
            f"Xabar: {message.text}"
        )
    except Exception:
        logging.exception("Operator xabari yuborilmadi.")
        await message.answer("Xabar yuborilmadi. Keyinroq urinib ko‘ring.")
        return

    await state.clear()

    await message.answer(
        "✅ Murojaatingiz operatorga yuborildi.",
        reply_markup=main_menu()
    )


# =====================================
# ADMIN BUYRUQLARI
# =====================================

def is_admin(message):
    return (
        message.from_user is not None
        and message.from_user.id == ADMIN_ID
        and ADMIN_ID != 0
    )


@dp.message(Command("drivers"))
async def admin_drivers(message: Message):
    if not is_admin(message):
        return

    drivers = get_drivers()

    if not drivers:
        await message.answer("Haydovchilar hozircha yo‘q.")
        return

    text = "👨‍✈️ HAYDOVCHILAR\n\n"

    for i, driver in enumerate(drivers, 1):
        text += (
            f"{i}. {driver['name']}\n"
            f"📞 {driver['phone']}\n"
            f"ID: {driver['id']}\n\n"
        )

    await message.answer(text)


@dp.message(Command("stats"))
async def admin_stats(message: Message):
    if not is_admin(message):
        return

    await message.answer(
        "📊 BOT STATISTIKASI\n\n"
        f"Buyurtmalar: {get_orders_count()}\n"
        f"Haydovchilar: {len(get_drivers())}\n"
        f"Toshkent vaqti: {current_time()}"
    )


# =====================================
# RENDER HEALTH SERVER
# =====================================

async def health_check(request):
    return web.Response(
        text="OK",
        status=200
    )


async def start_health_server():
    app = web.Application()

    app.router.add_get("/", health_check)
    app.router.add_get("/health", health_check)

    runner = web.AppRunner(app)

    await runner.setup()

    site = web.TCPSite(
        runner,
        "0.0.0.0",
        PORT
    )

    await site.start()

    logging.info("Health server port: %s", PORT)

    return runner


# =====================================
# MAIN
# =====================================

async def main():
    init_db()

    logging.info("SERVER UTC: %s", datetime.now(timezone.utc))
    logging.info("TOSHKENT VAQTI: %s", current_time())

    runner = None

    try:
        await bot.delete_webhook(
            drop_pending_updates=False
        )

        logging.info("Webhook o‘chirildi.")

        runner = await start_health_server()

        await dp.start_polling(
            bot,
            handle_signals=False,
            allowed_updates=dp.resolve_used_update_types()
        )

    finally:
        if runner:
            await runner.cleanup()

        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())