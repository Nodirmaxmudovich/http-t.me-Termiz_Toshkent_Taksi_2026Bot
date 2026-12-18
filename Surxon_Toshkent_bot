import asyncio
import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set")

DB = "taxi.db"

# O‘zbekiston Toshkent vaqti
UZ_TZ = ZoneInfo("Asia/Tashkent")


def uz_time():
    return datetime.now(UZ_TZ)


def db():
    con = sqlite3.connect(DB)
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


def save_user(user_id, name, phone=None, role="passenger"):
    con = db()

    con.execute("""
        INSERT INTO users(id, name, phone, role, created_at)
        VALUES(?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            phone=COALESCE(excluded.phone, users.phone),
            role=excluded.role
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

    rows = con.execute(
        "SELECT id, name, phone FROM users WHERE role='driver'"
    ).fetchall()

    con.close()
    return rows


def create_order(data):
    con = db()

    cur = con.execute("""
        INSERT INTO orders
        (user_id, direction, date, time, seats, pickup, phone, created_at)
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


class OrderForm(StatesGroup):
    direction = State()
    date = State()
    time = State()
    seats = State()
    pickup = State()
    phone = State()


class DriverForm(StatesGroup):
    phone = State()


def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🚕 Taksi buyurtma qilish")
            ],
            [
                KeyboardButton(text="👨‍✈️ Haydovchi bo‘lish")
            ],
            [
                KeyboardButton(text="📞 Operator bilan bog‘lanish")
            ]
        ],
        resize_keyboard=True
    )


def direction_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="Termiz ➡️ Toshkent")
            ],
            [
                KeyboardButton(text="Toshkent ➡️ Termiz")
            ],
            [
                KeyboardButton(text="⬅️ Orqaga")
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


bot = Bot(TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    save_user(
        message.from_user.id,
        message.from_user.full_name
    )

    await message.answer(
        "Assalomu alaykum! 🚕\n\n"
        "Termiz ↔ Toshkent taksi xizmatiga xush kelibsiz.\n"
        "Kerakli bo‘limni tanlang:",
        reply_markup=main_menu()
    )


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
            "Iltimos, tugmalardan birini tanlang."
        )
        return

    await state.update_data(direction=message.text)

    await state.set_state(OrderForm.date)

    await message.answer(
        "📅 Safar sanasini kiriting.\n"
        "Masalan: 28.08.2026"
    )


@dp.message(OrderForm.date)
async def order_date(message: Message, state: FSMContext):

    await state.update_data(
        date=message.text.strip()
    )

    await state.set_state(OrderForm.time)

    await message.answer(
        "⏰ Qulay vaqtni kiriting.\n"
        "Masalan: 08:00"
    )


@dp.message(OrderForm.time)
async def order_time(message: Message, state: FSMContext):

    await state.update_data(
        time=message.text.strip()
    )

    await state.set_state(OrderForm.seats)

    await message.answer(
        "👥 Nechta yo‘lovchi? (1–4)"
    )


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

    await state.update_data(seats=seats)

    await state.set_state(OrderForm.pickup)

    await message.answer(
        "📍 Qayerdan olib ketish kerak?\n"
        "Manzilni yozing."
    )


@dp.message(OrderForm.pickup)
async def order_pickup(message: Message, state: FSMContext):

    await state.update_data(
        pickup=message.text.strip()
    )

    await state.set_state(OrderForm.phone)

    await message.answer(
        "📞 Telefon raqamingizni yuboring:",
        reply_markup=phone_keyboard()
    )


@dp.message(OrderForm.phone, F.contact)
async def order_phone(message: Message, state: FSMContext):

    phone = message.contact.phone_number

    data = await state.get_data()

    data.update(
        user_id=message.from_user.id,
        phone=phone
    )

    order_id = create_order(data)

    save_user(
        message.from_user.id,
        message.from_user.full_name,
        phone
    )

    # Buyurtma berilgan Toshkent vaqti
    order_created = uz_time().strftime("%d.%m.%Y %H:%M:%S")

    text = (
        f"✅ Buyurtma qabul qilindi!\n\n"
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

    # Administratorga yuborish
    if ADMIN_ID:
        try:
            await bot.send_message(
                ADMIN_ID,
                "🆕 YANGI BUYURTMA\n\n" + text
            )
        except Exception as e:
            print(f"Admin xabari yuborilmadi: {e}")

    # Haydovchilarga yuborish
    for driver in get_drivers():
        try:
            await bot.send_message(
                driver["id"],
                "🆕 Yangi buyurtma mavjud!\n\n"
                f"🆔 #{order_id}\n"
                f"🚕 {data['direction']}\n"
                f"📅 {data['date']} {data['time']}\n"
                f"📍 {data['pickup']}\n"
                f"👥 {data['seats']} ta\n"
                f"🕒 Buyurtma berilgan vaqt: {order_created}"
            )
        except Exception as e:
            print(f"Haydovchiga xabar yuborilmadi: {e}")

    await state.clear()


@dp.message(OrderForm.phone)
async def order_phone_invalid(message: Message):
    await message.answer(
        "Iltimos, pastdagi tugma orqali "
        "telefon raqamingizni yuboring."
    )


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
                f"👨‍✈️ Yangi haydovchi:\n"
                f"Ism: {message.from_user.full_name}\n"
                f"ID: {message.from_user.id}\n"
                f"Telefon: {phone}"
            )
        except Exception as e:
            print(f"Admin xabari yuborilmadi: {e}")


@dp.message(DriverForm.phone)
async def driver_phone_invalid(message: Message):
    await message.answer(
        "Iltimos, pastdagi tugma orqali "
        "telefon raqamingizni yuboring."
    )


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
            print(f"Admin xabari yuborilmadi: {e}")

    else:
        await message.answer(
            "Operator hozircha sozlanmagan."
        )


async def health_server():

    async def handle(
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter
    ):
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

        except Exception:
            pass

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

    print(f"Health server running on port {PORT}")

    async with server:
        await server.serve_forever()


async def main():

    init_db()

    print("Bot ishga tushmoqda...")
    print(
        "Toshkent vaqti:",
        uz_time().strftime("%d.%m.%Y %H:%M:%S")
    )

    await asyncio.gather(
        dp.start_polling(bot),
        health_server()
    )


if __name__ == "__main__":
    asyncio.run(main())