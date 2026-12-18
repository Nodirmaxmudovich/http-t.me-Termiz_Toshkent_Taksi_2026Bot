import asyncio
import logging
import os
import sqlite3

from datetime import datetime, date, time
from zoneinfo import ZoneInfo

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


# ==========================================
# 1. ASOSIY SOZLAMALAR
# ==========================================

TOKEN = os.getenv("BOT_TOKEN")

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

PORT = int(os.getenv("PORT", "10000"))

DB_FILE = "taxi_bot.db"

TZ = ZoneInfo("Asia/Tashkent")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN sozlanmagan!")

if ADMIN_ID == 0:
    logging.warning("ADMIN_ID sozlanmagan!")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

bot = Bot(token=TOKEN)

dp = Dispatcher(storage=MemoryStorage())


def now():
    return datetime.now(TZ)


def current_time():
    return now().strftime("%d.%m.%Y %H:%M:%S")


# ==========================================
# 2. MA'LUMOTLAR BAZASI
# ==========================================

def get_db():

    con = sqlite3.connect(
        DB_FILE,
        timeout=30
    )

    con.row_factory = sqlite3.Row

    return con


def init_db():

    con = get_db()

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

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_orders_user
        ON orders(user_id)
    """)

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_role
        ON users(role)
    """)

    con.commit()
    con.close()

    logging.info("Database tayyor.")


def save_user(user_id, name, phone=None, role="passenger"):

    con = get_db()

    con.execute("""
        INSERT INTO users(
            id, name, phone, role, created_at
        )
        VALUES(?,?,?,?,?)

        ON CONFLICT(id) DO UPDATE SET

            name = excluded.name,

            phone = COALESCE(
                excluded.phone,
                users.phone
            ),

            role = CASE
                WHEN excluded.role = 'driver'
                THEN 'driver'
                ELSE users.role
            END

    """, (
        user_id,
        name,
        phone,
        role,
        now().isoformat()
    ))

    con.commit()
    con.close()


def get_drivers():

    con = get_db()

    rows = con.execute("""
        SELECT id, name, phone
        FROM users
        WHERE role = 'driver'
    """).fetchall()

    con.close()

    return rows


def create_order(data):

    con = get_db()

    cursor = con.execute("""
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
        now().isoformat()
    ))

    order_id = cursor.lastrowid

    con.commit()
    con.close()

    return order_id


def get_orders_count():

    con = get_db()

    result = con.execute("""
        SELECT COUNT(*) AS total
        FROM orders
    """).fetchone()

    con.close()

    return result["total"]


# ==========================================
# 3. HOLATLAR
# ==========================================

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

    message = State