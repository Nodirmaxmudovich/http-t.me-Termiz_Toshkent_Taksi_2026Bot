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

# ==============================
# SOZLAMALAR
# ==============================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set")

DB = "taxi.db"

# Toshkent vaqti
UZ_TZ = ZoneInfo("Asia/Tashkent")


def uz_time():
    return datetime.now(UZ_TZ)


# ==============================
# MA'LUMOTLAR BAZASI
# ==============================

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
        (user_id, direction, date, time, seats,
         pickup, phone, created_at)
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


# ==============================
# HOLATLAR
# ==============================

class OrderForm(StatesGroup):
    direction = State()
    date = State()
    time = State()
    seats = State()
    pickup = State()
    phone = State()


class DriverForm(StatesGroup):
    phone = State()


# ==============================
# TUGMALAR
# ==============================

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


# ==============================
# BOTNI ISHGA TUSHIRISH
# ==============================

bot = Bot(TOKEN)
dp = Dispatcher()


# ==============================
# START
# ==============================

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


# ==============================
# BUYURTMA BOSHLASH
# ==============================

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

    await state.update_data(
        direction=message.text
    )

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

    await state.update_data(
        seats=seats
    )

    await state.set_state(OrderForm.pickup)

        await message.answer(
        "📍 Qayerdan olib ketish kerak?\n"
        "Manzilni yozing."
    )