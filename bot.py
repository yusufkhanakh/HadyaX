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

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Message,
    Update,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("hadyax")

# ---------------- Sozlamalar ----------------
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "yusufxonpro1").lower().lstrip("@")
ADMIN_COINS = int(os.getenv("ADMIN_COINS", "10000000"))
START_COINS = int(os.getenv("START_COINS", "0"))
REF_INVITER = int(os.getenv("REF_INVITER", "5000"))
REF_FRIEND = int(os.getenv("REF_FRIEND", "1000"))
DAILY_COOLDOWN = 24 * 3600
COINS_PER_STAR = int(os.getenv("COINS_PER_STAR", "1000"))

MULTS = [(0.2, 38), (0.5, 30), (1, 18), (2, 9), (5, 4), (15, 1)]
CASES = [
    {"id": "starter", "name": "Starter", "price": 1_000, "c1": "#34d399", "c2": "#065f46", "emoji": "🍀"},
    {"id": "rare", "name": "Rare", "price": 5_000, "c1": "#fb923c", "c2": "#9a3412", "emoji": "🔥"},
    {"id": "epic", "name": "Epic", "price": 15_000, "c1": "#c084fc", "c2": "#4c1d95", "emoji": "💎"},
    {"id": "legend", "name": "Legendary", "price": 50_000, "c1": "#facc15", "c2": "#a16207", "emoji": "👑"},
]

bot: Bot | None = None
dp = Dispatcher()
BOT_USERNAME = ""
WEBAPP_URL = ""
BOT_TOKEN = "9214641185:AAGo-maiKi1Qdy8Futyz3aZCrtOr8bU7eVY"
GIFTS: dict[str, dict] = {}
_initialized = False

DB_PATH = Path(os.getenv("DB_PATH", "/tmp/data.db" if os.getenv("VERCEL") else "data.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

db = sqlite3.connect(str(DB_PATH), check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, username TEXT, name TEXT,
  coins INTEGER NOT NULL DEFAULT 0, ref_by INTEGER,
  invited INTEGER NOT NULL DEFAULT 0, last_daily REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, kind TEXT,
  detail TEXT, amount INTEGER, ts DATETIME DEFAULT CURRENT_TIMESTAMP
);
""")
db.commit()


def is_admin_name(username) -> bool:
    return (username or "").lower().lstrip("@") == ADMIN_USERNAME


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
    start = ADMIN_COINS if is_admin_name(u.get("username")) else START_COINS
    db.execute(
        "INSERT INTO users (id, username, name, coins, ref_by) VALUES (?,?,?,?,?)",
        (u["id"], u.get("username"), name, start, ref_by),
    )
    db.commit()
    return True


def get_user(uid: int):
    return db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def add_coins(uid: int, amount: int):
    db.execute("UPDATE users SET coins = MAX(0, coins + ?) WHERE id=?", (amount, uid))
    db.commit()


def log_hist(uid, kind, detail, amount):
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
    if bot is None:
        return
    try:
        res = await bot.get_available_gifts()
        GIFTS.clear()
        for g in sorted(res.gifts, key=lambda x: x.star_count):
            GIFTS[g.id] = {
                "id": g.id,
                "emoji": g.sticker.emoji or "🎁",
                "stars": g.star_count,
                "price": g.star_count * COINS_PER_STAR,
            }
        log.info("%d ta gift yuklandi", len(GIFTS))
    except Exception as e:
        log.error("Giftlarni yuklab bo'lmadi: %s", e)


def verify_init_data(init_data: str) -> dict | None:
    if not init_data or not BOT_TOKEN:
        return None
    data = dict(parse_qsl(init_data, keep_blank_values=True))
    received = data.pop("hash", None)
    if not received or "user" not in data:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, received):
        return None
    return json.loads(data["user"])


def ref_link(uid: int) -> str:
    if BOT_USERNAME:
        return f"https://t.me/{BOT_USERNAME}?start=ref_{uid}"
    return f"https://t.me/?start=ref_{uid}"


# ---------------- Bot buyruqlari ----------------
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
        add_coins(ref, REF_INVITER)
        add_coins(m.from_user.id, REF_FRIEND)
        db.execute("UPDATE users SET invited = invited + 1 WHERE id=?", (ref,))
        db.commit()
        log_hist(ref, "referral", str(m.from_user.id), REF_INVITER)
        extra = f"\n🤝 Do'st orqali keldingiz: <b>+{REF_FRIEND:,}</b> coin sovg'a!"
        if bot is not None:
            try:
                await bot.send_message(
                    ref,
                    f"🎉 Do'stingiz qo'shildi! <b>+{REF_INVITER:,}</b> coin oldingiz.",
                    parse_mode="HTML",
                )
            except Exception:
                pass

    kb = None
    if WEBAPP_URL:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🚀 Launch App", web_app=WebAppInfo(url=WEBAPP_URL))]]
        )

    await m.answer(
        f"👋 Salom, <b>{m.from_user.first_name}</b>!\n\n"
        "🎁 <b>HadyaX</b> — coin yig'ing, kreytlar oching va haqiqiy Telegram giftlarini oling.\n"
        "🆓 Har kuni bepul kreyt, do'st chaqirib esa coin ishlang!"
        f"{extra}\n\nBoshlash uchun pastdagi tugmani bosing 👇",
        reply_markup=kb,
        parse_mode="HTML",
    )


@dp.message(Command("give"))
async def give_cmd(m: Message):
    if not is_admin_name(m.from_user.username):
        return
    parts = (m.text or "").split()
    if len(parts) != 3 or not parts[2].lstrip("-").isdigit():
        return await m.answer("Format: /give @username 50000")
    u = find_user(parts[1])
    if not u:
        return await m.answer("Foydalanuvchi topilmadi (u botga /start bosgan bo'lishi kerak).")
    delta = int(parts[2])
    add_coins(u["id"], delta)
    log_hist(u["id"], "admin", "give", delta)
    await m.answer(f"✅ {u['username'] or u['id']} balansi: {get_user(u['id'])['coins']:,} coin")
    if bot is not None and delta > 0:
        try:
            await bot.send_message(u["id"], f"💰 Admin sizga {delta:,} coin berdi!")
        except Exception:
            pass


# ---------------- API ----------------
async def auth(request: web.Request):
    body = await request.json()
    user = verify_init_data(body.get("initData", ""))
    if not user:
        raise web.HTTPUnauthorized()
    upsert_user(user)
    return user, body


def me_payload(user: dict):
    row = get_user(user["id"])
    left = max(0, int(row["last_daily"] + DAILY_COOLDOWN - time.time()))
    return {
        "coins": row["coins"],
        "admin": is_admin_name(user.get("username")),
        "name": user.get("first_name", ""),
        "invited": row["invited"],
        "daily_left": left,
        "ref_link": ref_link(user["id"]),
        "ref_inviter": REF_INVITER,
        "ref_friend": REF_FRIEND,
        "gifts": list(GIFTS.values()),
        "cases": CASES,
        "mults": [m for m, _ in MULTS],
    }


async def api_me(request):
    user, _ = await auth(request)
    return web.json_response(me_payload(user))


async def api_daily(request):
    user, _ = await auth(request)
    row = get_user(user["id"])
    if time.time() - row["last_daily"] < DAILY_COOLDOWN:
        return web.json_response({"ok": False, "error": "Hali erta, keyinroq keling"})
    amount = random.choice([200, 300, 400, 500, 700, 1000, 1500, 2500])
    db.execute(
        "UPDATE users SET last_daily=?, coins=coins+? WHERE id=?",
        (time.time(), amount, user["id"]),
    )
    db.commit()
    log_hist(user["id"], "daily", "", amount)
    return web.json_response({"ok": True, "amount": amount, "coins": get_user(user["id"])["coins"]})


async def api_open(request):
    user, body = await auth(request)
    case = next((c for c in CASES if c["id"] == body.get("case")), None)
    if not case:
        return web.json_response({"ok": False, "error": "Kreyt topilmadi"})
    cur = db.execute(
        "UPDATE users SET coins=coins-? WHERE id=? AND coins>=?",
        (case["price"], user["id"], case["price"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return web.json_response({"ok": False, "error": "Coin yetarli emas"})
    mult = random.choices([m for m, _ in MULTS], weights=[w for _, w in MULTS], k=1)[0]
    amount = int(case["price"] * mult)
    add_coins(user["id"], amount)
    log_hist(user["id"], "case", case["id"], amount - case["price"])
    return web.json_response({
        "ok": True,
        "mult": mult,
        "amount": amount,
        "coins": get_user(user["id"])["coins"],
    })


async def api_buy(request):
    user, body = await auth(request)
    gift = GIFTS.get(str(body.get("gift_id")))
    if not gift:
        return web.json_response({"ok": False, "error": "Sovg'a topilmadi"})
    cur = db.execute(
        "UPDATE users SET coins=coins-? WHERE id=? AND coins>=?",
        (gift["price"], user["id"], gift["price"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return web.json_response({"ok": False, "error": "Coin yetarli emas"})
    try:
        if bot is None:
            raise RuntimeError("Bot obyekti mavjud emas")
        await bot.send_gift(user_id=user["id"], gift_id=gift["id"], text="HadyaX dan sovg'a 🎁")
    except Exception as e:
        add_coins(user["id"], gift["price"])
        log.error("send_gift xato: %s", e)
        return web.json_response({
            "ok": False,
            "error": "Gift yuborilmadi (bot Stars balansi yetarli emas). Coin qaytarildi.",
        })
    log_hist(user["id"], "gift", gift["id"], -gift["price"])
    return web.json_response({"ok": True, "coins": get_user(user["id"])["coins"]})


async def api_give(request):
    user, body = await auth(request)
    if not is_admin_name(user.get("username")):
        raise web.HTTPForbidden()
    u = find_user(str(body.get("target", "")))
    try:
        amount = int(body.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0
    if not u:
        return web.json_response({"ok": False, "error": "Foydalanuvchi topilmadi (u /start bosishi kerak)"})
    add_coins(u["id"], amount)
    log_hist(u["id"], "admin", "give", amount)
    if bot is not None and amount > 0:
        try:
            await bot.send_message(u["id"], f"💰 Admin sizga {amount:,} coin berdi!")
        except Exception:
            pass
    return web.json_response({"ok": True, "coins": get_user(u["id"])["coins"]})


def resolve_html_path() -> Path:
    base = Path(__file__).parent
    candidates = [
        base / "webapp" / "index.html",
        base / "index.html",
        base / "index (1).html",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


async def index(_):
    html_file = resolve_html_path()
    if not html_file.exists():
        return web.Response(status=404, text="index.html topilmadi")
    return web.FileResponse(html_file, headers={"Cache-Control": "no-store"})


async def webhook(request: web.Request):
    await setup_runtime()
    if bot is None:
        raise web.HTTPServiceUnavailable(text="BOT_TOKEN sozlanmagan")
    data = await request.json()
    update = Update.model_validate(data)
    await dp.feed_update(bot, update)
    return web.Response(text="ok")


async def setup_runtime(token: str | None = None, webapp_url: str | None = None, configure_menu: bool = True):
    global bot, BOT_USERNAME, WEBAPP_URL, BOT_TOKEN, _initialized

    resolved_token = (token or os.getenv("BOT_TOKEN") or BOT_TOKEN or "").strip()
    resolved_url = (webapp_url or os.getenv("WEBAPP_URL") or WEBAPP_URL or "").strip()

    if resolved_token and (bot is None or resolved_token != BOT_TOKEN):
        BOT_TOKEN = resolved_token
        bot = Bot(BOT_TOKEN)
        _initialized = False

    if resolved_url:
        WEBAPP_URL = resolved_url

    if bot is not None and not _initialized:
        me = await bot.get_me()
        BOT_USERNAME = me.username or ""
        await load_gifts()
        if configure_menu and WEBAPP_URL.startswith("https://"):
            try:
                await bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(text="HadyaX", web_app=WebAppInfo(url=WEBAPP_URL))
                )
            except Exception as e:
                log.warning("Menu tugmasi o'rnatilmadi: %s", e)
        _initialized = True


def create_app() -> web.Application:
    app = web.Application()
    app.add_routes([
        web.get("/", index),
        web.post("/api/me", api_me),
        web.post("/api/daily", api_daily),
        web.post("/api/open", api_open),
        web.post("/api/buy", api_buy),
        web.post("/api/give", api_give),
        web.post("/webhook", webhook),
    ])
    return app


# ---------------- Ishga tushirish ----------------
async def run(token: str = "", webapp_url: str = "", port: int = 8080):
    await setup_runtime(token=token, webapp_url=webapp_url, configure_menu=True)
    if bot is None:
        raise RuntimeError("BOT_TOKEN topilmadi. Muhit o'zgaruvchisini kiriting.")

    log.info("Bot: @%s | Mini-ilova: %s", BOT_USERNAME, WEBAPP_URL)
    app = create_app()
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()

    await bot.delete_webhook(drop_pending_updates=True)
    print(f"\n✅ Bot ishlayapti: https://t.me/{BOT_USERNAME}\n")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(
        run(
            token=os.getenv("BOT_TOKEN", ""),
            webapp_url=os.getenv("WEBAPP_URL", ""),
            port=int(os.getenv("PORT", "8080")),
        )
    )
