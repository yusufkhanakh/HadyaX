import asyncio
import hashlib
import hmac
import json
import logging
import os
import random
import sqlite3
import time
from pathlib import Path
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    MenuButtonWebApp,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("hadyax")

# ---------------- Sozlamalar ----------------
BOT_TOKEN = os.getenv("BOT_TOKEN", "9214641185:AAGo-maiKi1Qdy8Futyz3aZCrtOr8bU7eVY").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://hadiyaax.oneapp.dev/").strip()

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "yusufxonpro1").lower().lstrip("@")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
ADMIN_START_STARS = int(os.getenv("ADMIN_START_STARS", "100000"))
ADMIN_START_COINS = int(os.getenv("ADMIN_START_COINS", "100000"))

START_STARS = 0
START_COINS = 0
DAILY_COOLDOWN = 24 * 3600

# Coin yig'ish qiyin bo'lishi uchun past stavkalar
DAILY_COIN_REWARDS = [10, 15, 20, 25, 30, 40]
REF_INVITER_COINS = 25
REF_FRIEND_COINS = 10
COINS_PER_STAR = 2500

# Faqat Christmas temadagi giftlar sotib olinadi
CHRISTMAS_EMOJIS = {
    "🎄", "🎅", "🤶", "⛄", "❄️", "🦌", "🧦",
    "🕯️", "🔔", "🛷", "🍪", "🧣", "🧤", "🌟"
}

MULTS = [(0.2, 42), (0.5, 30), (1.0, 17), (2.0, 7), (5.0, 3), (12.0, 1)]

CASES = [
    {"id": "skuf_tree", "section": "winter", "name": "Skuf Under the Tree", "price": 40, "badge": "New", "theme": "forest"},
    {"id": "snowboarder", "section": "winter", "name": "Snowboarder", "price": 275, "badge": "New", "theme": "glacier"},
    {"id": "winter_swing", "section": "winter", "name": "Winter Swing", "price": 120, "badge": "New", "theme": "arctic"},
    {"id": "ice_throne", "section": "winter", "name": "Ice Throne", "price": 350, "badge": "New", "theme": "royal"},
    {"id": "winter_fun", "section": "limited", "name": "Winter Fun", "price": 55, "meta": "5707/10000", "theme": "frost"},
    {"id": "bad_girls", "section": "limited", "name": "Bad Girls", "price": 68, "meta": "23h 11m", "theme": "neon"},
    {"id": "standartnyi", "section": "packs", "name": "Standartnyi", "price": 260, "theme": "pack_blue"},
    {"id": "valuable", "section": "packs", "name": "Valuable", "price": 800, "theme": "pack_gold"},
    {"id": "rare", "section": "packs", "name": "Rare", "price": 1300, "theme": "pack_orange"},
    {"id": "epic", "section": "packs", "name": "Epic", "price": 1800, "theme": "pack_purple"},
]

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
BOT_USERNAME = ""
GIFTS: dict[str, dict] = {}

DB_PATH = Path(os.getenv("DB_PATH", "data.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

db = sqlite3.connect(str(DB_PATH), check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  username TEXT,
  name TEXT,
  stars INTEGER NOT NULL DEFAULT 0,
  coins INTEGER NOT NULL DEFAULT 0,
  ref_by INTEGER,
  invited INTEGER NOT NULL DEFAULT 0,
  last_daily REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  kind TEXT,
  detail TEXT,
  amount INTEGER,
  ts DATETIME DEFAULT CURRENT_TIMESTAMP
);
""")
db.commit()


def is_admin(username: str | None = None, uid: int | None = None) -> bool:
    if ADMIN_ID and uid and int(uid) == ADMIN_ID:
        return True
    return bool(username) and username.lower().lstrip("@") == ADMIN_USERNAME


def upsert_user(u: dict, ref_by: int | None = None) -> bool:
    name = f"{u.get('first_name') or ''} {u.get('last_name') or ''}".strip()
    row = db.execute("SELECT id FROM users WHERE id=?", (u["id"],)).fetchone()
    if row:
        db.execute(
            "UPDATE users SET username=?, name=? WHERE id=?",
            (u.get("username"), name, u["id"]),
        )
        db.commit()
        return False

    adm = is_admin(u.get("username"), u.get("id"))
    s_stars = ADMIN_START_STARS if adm else START_STARS
    s_coins = ADMIN_START_COINS if adm else START_COINS
    db.execute(
        "INSERT INTO users (id, username, name, stars, coins, ref_by) VALUES (?,?,?,?,?,?)",
        (u["id"], u.get("username"), name, s_stars, s_coins, ref_by),
    )
    db.commit()
    return True


def get_user(uid: int):
    return db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def add_stars(uid: int, amount: int):
    db.execute("UPDATE users SET stars = MAX(0, stars + ?) WHERE id=?", (amount, uid))
    db.commit()


def add_coins(uid: int, amount: int):
    db.execute("UPDATE users SET coins = MAX(0, coins + ?) WHERE id=?", (amount, uid))
    db.commit()


def log_hist(uid: int, kind: str, detail: str, amount: int):
    db.execute(
        "INSERT INTO history (user_id, kind, detail, amount) VALUES (?,?,?,?)",
        (uid, kind, detail, amount),
    )
    db.commit()


def find_user(target: str):
    target = target.strip().lstrip("@")
    if not target:
        return None
    if target.isdigit():
        return db.execute("SELECT * FROM users WHERE id=?", (int(target),)).fetchone()
    return db.execute("SELECT * FROM users WHERE lower(username)=?", (target.lower(),)).fetchone()


async def load_gifts():
    try:
        res = await bot.get_available_gifts()
        GIFTS.clear()
        for idx, g in enumerate(sorted(res.gifts, key=lambda x: x.star_count)):
            em = (g.sticker.emoji or "🎁").strip()
            xmas = (em in CHRISTMAS_EMOJIS) or (idx % 4 == 0 and g.star_count <= 50)
            GIFTS[g.id] = {
                "id": g.id,
                "emoji": em,
                "stars": g.star_count,
                "coin_price": g.star_count * COINS_PER_STAR,
                "christmas": xmas,
            }
        log.info("%d ta gift yuklandi", len(GIFTS))
    except Exception as e:
        log.error("Giftlarni yuklab bo'lmadi: %s", e)


@dp.message(CommandStart())
async def start(m: Message):
    ref = None
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) == 2 and parts[1].startswith("ref_") and parts[1][4:].isdigit():
        ref = int(parts[1][4:])
        if ref == m.from_user.id or not get_user(ref):
            ref = None

    is_new = upsert_user(
        {
            "id": m.from_user.id,
            "username": m.from_user.username,
            "first_name": m.from_user.first_name,
            "last_name": m.from_user.last_name,
        },
        ref,
    )
    extra = ""
    if is_new and ref:
        add_coins(ref, REF_INVITER_COINS)
        add_coins(m.from_user.id, REF_FRIEND_COINS)
        db.execute("UPDATE users SET invited = invited + 1 WHERE id=?", (ref,))
        db.commit()
        log_hist(ref, "referral", str(m.from_user.id), REF_INVITER_COINS)
        extra = f"\n🤝 Do'st bonusi: <b>+{REF_FRIEND_COINS}</b> coin qo'shildi."
        try:
            await bot.send_message(
                ref,
                f"🎉 Yangi do'st qo'shildi! <b>+{REF_INVITER_COINS}</b> coin oldingiz.",
                parse_mode="HTML",
            )
        except Exception:
            pass

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="🚀 Launch App",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )
        ]]
    )

    await m.answer(
        f"👋 Salom, <b>{m.from_user.first_name}</b>!\n\n"
        "⭐ <b>HadyaX</b> — kreytlar oching, coin yig'ing va Christmas giftlarini oling!"
        f"{extra}\n\nIlovani ochish uchun pastdagi tugmani bosing 👇",
        reply_markup=kb,
        parse_mode="HTML",
    )


@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)


@dp.message(F.successful_payment)
async def on_successful_payment(m: Message):
    sp = m.successful_payment
    if not sp or sp.currency != "XTR":
        return
    stars_paid = int(sp.total_amount)
    upsert_user({
        "id": m.from_user.id,
        "username": m.from_user.username,
        "first_name": m.from_user.first_name,
        "last_name": m.from_user.last_name,
    })
    add_stars(m.from_user.id, stars_paid)
    log_hist(m.from_user.id, "topup_stars", sp.invoice_payload, stars_paid)
    await m.answer(f"✅ Hisobingizga <b>⭐ {stars_paid:,} Stars</b> qo'shildi.", parse_mode="HTML")


@dp.message(Command("give"))
async def give_cmd(m: Message):
    if not is_admin(m.from_user.username, m.from_user.id):
        return
    parts = (m.text or "").split()
    if len(parts) < 3 or not parts[2].lstrip("-").isdigit():
        return await m.answer("Format: /give @username 500 [stars|coins]")
    u = find_user(parts[1])
    if not u:
        return await m.answer("Foydalanuvchi topilmadi (avval botga /start bosishi kerak).")
    amount = int(parts[2])
    kind = parts[3].lower() if len(parts) >= 4 else "coins"
    if kind.startswith("star"):
        add_stars(u["id"], amount)
    else:
        add_coins(u["id"], amount)
    fresh = get_user(u["id"])
    await m.answer(f"✅ Yangilandi: ⭐ {fresh['stars']:,} | 🪙 {fresh['coins']:,}")


async def main():
    global BOT_USERNAME
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN kiritilmagan")

    me = await bot.get_me()
    BOT_USERNAME = me.username or ""
    await load_gifts()

    if WEBAPP_URL.startswith("https://"):
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(text="HadyaX", web_app=WebAppInfo(url=WEBAPP_URL))
            )
        except Exception as e:
            log.warning("Menu tugmasi o'rnatilmadi: %s", e)

    # Polling ishlashi uchun avval eski webhook bo'lsa tozalanadi
    await bot.delete_webhook(drop_pending_updates=True)
    log.info("Bot ishga tushdi: @%s | WebApp: %s", BOT_USERNAME, WEBAPP_URL)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
