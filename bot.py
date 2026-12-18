import asyncio
import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

# =================================
# SOZLAMALAR
# =================================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))

DB = "taxi.db"

UZ_TZ = ZoneInfo("Asia/Tashkent")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi!")

bot = Bot(token=TOKEN)

dp = Dispatcher(storage=MemoryStorage())


def uz_time():
    return datetime.now(UZ_TZ)


# =================================
# MA'LUMOTLAR BAZASI
# =================================

def db():
    con = sqlite3.connect(DB, timeout=30)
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

    print("Ma'lumotlar bazasi tayyor.")


def save_user(user_id, name, phone=None, role="passenger"):
    con = db()

    con.execute("""
        INSERT INTO users(id, name, phone, role, created_at)
        VALUES(?,?,?,?,?)

        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            phone=COALESCE(excluded.phone, users.phone)
    """, (
        user_id,
        name,
        phone,
        role,
        uz_time().isoformat()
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
        uz_time().isoformat()
    ))

    order_id = cur.lastrowid

    con.commit()
    con.close()

    return order_id


# =================================
# FOYDALANUVCHI HOLATLARI
# =================================

class OrderForm(StatesGroup):
    direction = State()
    date = State()
    time = State()
    seats = State()
    pickup = State()
    phone = State()


class DriverForm(StatesGroup):
    phone = State()


# =================================
# TUGMALAR
# =================================

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="🚕 Taksi buyurtma qilish"
                )
            ],
            [
                KeyboardButton(
                    text="👨‍✈️ Haydovchi bo‘lish"
                )
            ],
            [
                KeyboardButton(
                    text="📞 Operator bilan bog‘lanish"
                )
            ]
        ],
        resize_keyboard=True
    )


def direction_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="Termiz ➡️ Toshkent"
                )
            ],
            [
                KeyboardButton(
                    text="Toshkent ➡️ Termiz"
                )
            ],
            [
                KeyboardButton(
                    text="⬅️ Orqaga"
                )
            ]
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


# =================================
# START
# =================================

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


# =================================
# BUYURTMA BOSHLASH
# =================================

@dp.message(F.text == "🚕 Taksi buyurtma qilish")
async def order_start(message: Message, state: FSMContext):

    await state.set_state(OrderForm.direction)

    await message.answer(
        "Yo‘nalishni tanlang:",
        reply_markup=direction_menu()
    )


@dp.message(OrderForm.direction)
async def order_direction(message: Message, state: FSMContext):

    if message.text == "⬅️ Orqaga":

        await state.clear()

        await message.answer(
            "Bosh menyu:",
            reply_markup=main_menu()
        )

        return

    if message.text not in (
        "Termiz ➡️ Toshkent",
        "Toshkent ➡️ Termiz"
    ):

        await message.answer(
            "Iltimos, yo‘nalishni tugmalar orqali tanlang."
        )

        return

    await state.update_data(
        direction=message.text
    )

    await state.set_state(OrderForm.date)

    await message.answer(
        "📅 Safar sanasini kiriting.\n"
        "Masalan: 28.08.2026"
    )


# =================================
# SAFAR SANASI
# =================================

@dp.message(OrderForm.date)
async def order_date(message: Message, state: FSMContext):

    if not message.text:
        await message.answer("Sanani matn shaklida kiriting.")
        return

    await state.update_data(
        date=message.text.strip()
    )

    await state.set_state(OrderForm.time)

    await message.answer(
        "⏰ Qulay vaqtni kiriting.\n"
        "Masalan: 08:00"
    )


# =================================
# SAFAR VAQTI
# =================================

@dp.message(OrderForm.time)
async def order_time(message: Message, state: FSMContext):

    if not message.text:
        await message.answer("Vaqtni kiriting.")
        return

    await state.update_data(
        time=message.text.strip()
    )

    await state.set_state(OrderForm.seats)

    await message.answer(
        "👥 Nechta yo‘lovchi? (1–4)"
    )


# =================================
# YO'LOVCHILAR SONI
# =================================

@dp.message(OrderForm.seats)
async def order_seats(message: Message, state: FSMContext):

    try:
        seats = int(message.text)

        if seats < 1 or seats > 4:
            raise ValueError

    except (ValueError, TypeError):

        await message.answer(
            "1 dan 4 gacha son kiriting."
        )

        return

    await state.update_data(
        seats=seats
    )

    await state.set_state(OrderForm.pickup)

    await message.answer(
        "📍 Qayerdan olib ketish kerak?\n"
        "Manzilni yozing."
    )


# =================================
# MANZIL
# =================================

@dp.message(OrderForm.pickup)
async def order_pickup(message: Message, state: FSMContext):

    if not message.text:
        await message.answer("Iltimos, manzilni yozing.")
        return

    await state.update_data(
        pickup=message.text.strip()
    )

    await state.set_state(OrderForm.phone)

    await message.answer(
        "📞 Telefon raqamingizni yuboring:",
        reply_markup=phone_keyboard()
    )


# =================================
# TELEFON VA BUYURTMA
# =================================

@dp.message(OrderForm.phone, F.contact)
async def order_phone(message: Message, state: FSMContext):

    phone = message.contact.phone_number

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

    order_created = uz_time().strftime(
        "%d.%m.%Y %H:%M:%S"
    )

    text = (
        "✅ BUYURTMA QABUL QILINDI!\n\n"
        f"🆔 Buyurtma: #{order_id}\n"
        f"🚕 Yo‘nalish: {data['direction']}\n"
        f"📅 Sana: {data['date']}\n"
        f"⏰ Safar vaqti: {data['time']}\n"
        f"👥 Yo‘lovchi: {data['seats']} ta\n"
        f"📍 Manzil: {data['pickup']}\n"
        f"📞 Telefon: {phone}\n"
        f"🕒 Buyurtma berilgan vaqt: {order_created}\n\n"
        "Operator/haydovchi tasdiqlashini kuting."
    )

    await message.answer(
        text,
        reply_markup=main_menu()
    )

    # ADMINISTRATORGA

    if ADMIN_ID:

        try:
            await bot.send_message(
                ADMIN_ID,
                "🆕 YANGI BUYURTMA\n\n" + text
            )

        except Exception as e:
            print("Admin xatosi:", repr(e))

    # HAYDOVCHILARGA

    for driver in get_drivers():

        try:
            await bot.send_message(
                driver["id"],
                "🆕 YANGI BUYURTMA MAVJUD!\n\n"
                f"🆔 Buyurtma: #{order_id}\n"
                f"🚕 Yo‘nalish: {data['direction']}\n"
                f"📅 Sana: {data['date']}\n"
                f"⏰ Safar vaqti: {data['time']}\n"
                f"👥 Yo‘lovchi: {data['seats']} ta\n"
                f"📍 Manzil: {data['pickup']}\n"
                f"🕒 Buyurtma vaqti: {order_created}"
            )

        except Exception as e:
            print(
                f"Haydovchi {driver['id']} xatosi:",
                repr(e)
            )

    await state.clear()


@dp.message(OrderForm.phone)
async def order_phone_invalid(message: Message):

    await message.answer(
        "Iltimos, pastdagi tugma orqali "
        "telefon raqamingizni yuboring."
    )


# =================================
# HAYDOVCHI RO'YXATDAN O'TISHI
# =================================

@dp.message(F.text == "👨‍✈️ Haydovchi bo‘lish")
async def driver_start(message: Message, state: FSMContext):

    await state.set_state(DriverForm.phone)

    await message.answer(
        "Haydovchi sifatida ro‘yxatdan o‘tish "
        "uchun telefon raqamingizni yuboring.",
        reply_markup=phone_keyboard()
    )


@dp.message(DriverForm.phone, F.contact)
async def driver_register(message: Message, state: FSMContext):

    phone = message.contact.phone_number

    save_user(
        message.from_user.id,
        message.from_user.full_name,
        phone,
        "driver"
    )

    await state.clear()

    await message.answer(
        "✅ Siz haydovchi sifatida ro‘yxatdan o‘tdingiz.\n"
        "Yangi buyurtmalar shu bot orqali yuboriladi.",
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

        except Exception as e:
            print("Admin xatosi:", repr(e))


@dp.message(DriverForm.phone)
async def driver_phone_invalid(message: Message):

    await message.answer(
        "Iltimos, telefon raqamingizni "
        "pastdagi tugma orqali yuboring."
    )


# =================================
# OPERATOR BILAN BOG'LANISH
# =================================

@dp.message(F.text == "📞 Operator bilan bog‘lanish")
async def operator(message: Message):

    if ADMIN_ID:

        await message.answer(
            "📞 Operatorga murojaat qilish uchun "
            "xabar yuboring. Tez orada bog‘lanamiz."
        )

        try:
            await bot.send_message(
                ADMIN_ID,
                f"📞 Mijoz #{message.from_user.id} "
                "operator bilan bog‘lanmoqchi."
            )

        except Exception as e:
            print("Admin xatosi:", repr(e))

    else:

        await message.answer(
            "Operator hozircha sozlanmagan."
        )


# =================================
# RENDER HEALTH SERVER
# =================================

async def health_server():

    async def handle(reader, writer):

        try:
            await reader.read(1024)

            response = (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/plain\r\n"
                "Content-Length: 2\r\n"
                "Connection: close\r\n"
                "\r\n"
                "OK"
            )

            writer.write(response.encode())
            await writer.drain()

        except Exception as e:
            print("Health server xatosi:", repr(e))

        finally:
            writer.close()

            try:
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(
        handle,
        "0.0.0.0",
        PORT
    )

    print(f"Health server port: {PORT}")

    async with server:
        await server.serve_forever()


# =================================
# BOTNI ISHGA TUSHIRISH
# =================================

async def main():

    init_db()

    print("Bot ishga tushmoqda...")

    # Eski webhookni o'chirish.
    # Navbatdagi xabarlar saqlanadi.
    await bot.delete_webhook(
        drop_pending_updates=False
    )

    print("Telegram webhook o'chirildi.")

    print(
        "Toshkent vaqti:",
        uz_time().strftime("%d.%m.%Y %H:%M:%S")
    )

    health_task = asyncio.create_task(
        health_server()
    )

    try:
        await dp.start_polling(
            bot,
            handle_signals=False
        )

    finally:
        health_task.cancel()

        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())