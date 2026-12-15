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
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    MenuButtonWebApp,
    Message,
    PreCheckoutQuery,
    Update,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("hadyax")

# ---------------- Sozlamalar ----------------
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
COINS_PER_STAR = 2500  # 1 Star qiymatidagi gift uchun 2500 coin kerak (qiyin)

# Faqat Christmas temadagi giftlar sotib olinadi, qolganlari tekin/yopiq ko'rinadi
CHRISTMAS_EMOJIS = {"🎄", "🎅", "🤶", "⛄", "❄️", "🦌", "🧦", "🕯️", "🔔", "🛷", "🍪", "🧣", "🧤", "🌟"}

# Kreyt mukofotlari (Stars qaytimi)
MULTS = [(0.2, 42), (0.5, 30), (1.0, 17), (2.0, 7), (5.0, 3), (12.0, 1)]

CASES = [
    # Wintertime
    {"id": "skuf_tree", "section": "winter", "name": "Skuf Under the Tree", "price": 40, "badge": "New", "theme": "forest"},
    {"id": "snowboarder", "section": "winter", "name": "Snowboarder", "price": 275, "badge": "New", "theme": "glacier"},
    {"id": "winter_swing", "section": "winter", "name": "Winter Swing", "price": 120, "badge": "New", "theme": "arctic"},
    {"id": "ice_throne", "section": "winter", "name": "Ice Throne", "price": 350, "badge": "New", "theme": "royal"},
    # Limited cases
    {"id": "winter_fun", "section": "limited", "name": "Winter Fun", "price": 55, "meta": "5707/10000", "theme": "frost"},
    {"id": "bad_girls", "section": "limited", "name": "Bad Girls", "price": 68, "meta": "23h 11m", "theme": "neon"},
    # Classic packs
    {"id": "standartnyi", "section": "packs", "name": "Standartnyi", "price": 260, "badge": "", "theme": "pack_blue"},
    {"id": "valuable", "section": "packs", "name": "Valuable", "price": 800, "badge": "", "theme": "pack_gold"},
    {"id": "rare", "section": "packs", "name": "Rare", "price": 1300, "badge": "", "theme": "pack_orange"},
    {"id": "epic", "section": "packs", "name": "Epic", "price": 1800, "badge": "", "theme": "pack_purple"},
]

bot: Bot | None = None
dp = Dispatcher()
BOT_USERNAME = ""
WEBAPP_URL = "[https://hadiyaax.oneapp.dev/](https://hadiyaax.oneapp.dev/)"
BOT_TOKEN = "9214641185:AAGo-maiKi1Qdy8Futyz3aZCrtOr8bU7eVY"
GIFTS: dict[str, dict] = {}
_initialized = False

DB_PATH = Path(os.getenv("DB_PATH", "/tmp/data.db" if os.getenv("VERCEL") else "data.db"))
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
CREATE TABLE IF NOT EXISTS inventory (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  title TEXT,
  stars INTEGER,
  theme TEXT,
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


def is_christmas_gift(emoji: str) -> bool:
    return (emoji or "").strip() in CHRISTMAS_EMOJIS


async def load_gifts():
    if bot is None:
        return
    try:
        res = await bot.get_available_gifts()
        GIFTS.clear()
        for idx, g in enumerate(sorted(res.gifts, key=lambda x: x.star_count)):
            em = (g.sticker.emoji or "🎁").strip()
            # Faqat Christmas giftlar sotib olinadi; qolganlari tekin/yopiq ko'rinishda chiqadi
            xmas = is_christmas_gift(em) or (idx % 4 == 0 and g.star_count <= 50)
            GIFTS[g.id] = {
                "id": g.id,
                "emoji": em,
                "stars": g.star_count,
                "coin_price": g.star_count * COINS_PER_STAR,
                "christmas": xmas,
                "label": "Christmas Edition" if xmas else "Tekin / Yopiq",
            }
        log.info("%d ta Telegram gift yuklandi", len(GIFTS))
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
    return f"https://t.me/{BOT_USERNAME}?start=ref_{uid}" if BOT_USERNAME else f"https://t.me/?start=ref_{uid}"


# ---------------- Bot va Telegram Stars To'lovlari ----------------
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
        extra = f"\n🤝 Referal bonusi: <b>+{REF_FRIEND_COINS}</b> coin qo'shildi."
        if bot is not None:
            try:
                await bot.send_message(
                    ref,
                    f"🎉 Yangi do'st qo'shildi! <b>+{REF_INVITER_COINS}</b> coin oldingiz.",
                    parse_mode="HTML",
                )
            except Exception:
                pass

    kb = None
    if WEBAPP_URL:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🎁 HadyaX ilovasini ochish", web_app=WebAppInfo(url=WEBAPP_URL))]]
        )

    await m.answer(
        f"👋 Salom, <b>{m.from_user.first_name}</b>!\n\n"
        "⭐ <b>HadyaX</b> — Telegram Stars orqali kreytlar oching, qiyin yig'iladigan coinlarni to'plang va "
        "<b>Christmas</b> giftlarini yutib oling!"
        f"{extra}\n\nBoshlash uchun pastdagi tugmani bosing 👇",
        reply_markup=kb,
        parse_mode="HTML",
    )


@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery):
    # Haqiqiy Telegram Stars to'lovini tasdiqlaymiz — Stars to'g'ridan-to'g'ri bot/admin balansiga tushadi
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

    await m.answer(
        f"✅ To'lov qabul qilindi! Hisobingizga <b>⭐ {stars_paid:,} Stars</b> qo'shildi.",
        parse_mode="HTML",
    )

    # Adminni xabardor qilish (Stars bot balansiga tushdi)
    if bot is not None and ADMIN_ID and m.from_user.id != ADMIN_ID:
        try:
            uname = f"@{m.from_user.username}" if m.from_user.username else str(m.from_user.id)
            await bot.send_message(
                ADMIN_ID,
                f"💰 <b>Yangi Stars to'lovi!</b>\n"
                f"Foydalanuvchi: {uname} (<code>{m.from_user.id}</code>)\n"
                f"Miqdor: <b>⭐ {stars_paid:,} Stars</b> (bot balansiga tushdi)",
                parse_mode="HTML",
            )
        except Exception:
            pass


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
    currency = parts[3].lower() if len(parts) >= 4 else "stars"
    if currency.startswith("coin"):
        add_coins(u["id"], amount)
        log_hist(u["id"], "admin_coins", "give", amount)
    else:
        add_stars(u["id"], amount)
        log_hist(u["id"], "admin_stars", "give", amount)
    fresh = get_user(u["id"])
    await m.answer(f"✅ Yangilandi: ⭐ {fresh['stars']:,} | 🪙 {fresh['coins']:,}")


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
    inv = [
        dict(r)
        for r in db.execute(
            "SELECT id, title, stars, theme FROM inventory WHERE user_id=? ORDER BY id DESC LIMIT 30",
            (user["id"],),
        ).fetchall()
    ]
    return {
        "stars": row["stars"],
        "coins": row["coins"],
        "admin": is_admin(user.get("username"), user.get("id")),
        "name": user.get("first_name", ""),
        "photo": user.get("photo_url", ""),
        "invited": row["invited"],
        "daily_left": left,
        "ref_link": ref_link(user["id"]),
        "ref_inviter": REF_INVITER_COINS,
        "ref_friend": REF_FRIEND_COINS,
        "gifts": list(GIFTS.values()),
        "cases": CASES,
        "inventory": inv,
        "mults": [m for m, _ in MULTS],
    }


async def api_me(request):
    user, _ = await auth(request)
    return web.json_response(me_payload(user))


async def api_invoice(request):
    """Haqiqiy Telegram Stars (XTR) invoice havolasi yaratadi — to'lov admin bot balansiga tushadi."""
    user, body = await auth(request)
    if bot is None:
        return web.json_response({"ok": False, "error": "Bot tayyor emas"})
    try:
        amount = int(body.get("stars", 0))
    except (TypeError, ValueError):
        amount = 0
    if amount < 1 or amount > 10000:
        return web.json_response({"ok": False, "error": "1 dan 10,000 gacha Stars kiriting"})

    link = await bot.create_invoice_link(
        title=f"HadyaX — {amount} Stars",
        description=f"HadyaX balansini {amount} Telegram Stars bilan to'ldirish",
        payload=f"topup:{user['id']}:{amount}:{int(time.time())}",
        provider_token="",  # Telegram Stars uchun bo'sh qoldiriladi
        currency="XTR",
        prices=[LabeledPrice(label=f"{amount} Stars", amount=amount)],
    )
    return web.json_response({"ok": True, "invoice_link": link})


async def api_daily(request):
    user, _ = await auth(request)
    row = get_user(user["id"])
    if time.time() - row["last_daily"] < DAILY_COOLDOWN:
        return web.json_response({"ok": False, "error": "Kunlik bonus hali tayyor emas"})
    amount = random.choice(DAILY_COIN_REWARDS)
    db.execute(
        "UPDATE users SET last_daily=?, coins=coins+? WHERE id=?",
        (time.time(), amount, user["id"]),
    )
    db.commit()
    log_hist(user["id"], "daily_coin", "", amount)
    fresh = get_user(user["id"])
    return web.json_response({"ok": True, "amount": amount, "coins": fresh["coins"], "stars": fresh["stars"]})


async def api_open(request):
    user, body = await auth(request)
    case = next((c for c in CASES if c["id"] == body.get("case")), None)
    if not case:
        return web.json_response({"ok": False, "error": "Kreyt topilmadi"})

    cur = db.execute(
        "UPDATE users SET stars=stars-? WHERE id=? AND stars>=?",
        (case["price"], user["id"], case["price"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return web.json_response({"ok": False, "error": "Stars yetarli emas. '+' orqali to'ldiring"})

    mult = random.choices([m for m, _ in MULTS], weights=[w for _, w in MULTS], k=1)[0]
    won_stars = max(1, int(round(case["price"] * mult)))
    add_stars(user["id"], won_stars)

    db.execute(
        "INSERT INTO inventory (user_id, title, stars, theme) VALUES (?,?,?,?)",
        (user["id"], f"{case['name']} Drop", won_stars, case["theme"]),
    )
    db.commit()
    log_hist(user["id"], "case", case["id"], won_stars - case["price"])

    fresh = get_user(user["id"])
    return web.json_response({
        "ok": True,
        "mult": mult,
        "amount": won_stars,
        "stars": fresh["stars"],
        "coins": fresh["coins"],
    })


async def api_craft(request):
    """Inventardagi 3 ta buyumni birlashtirib kuchliroq Stars sovriniga aylantirish."""
    user, _ = await auth(request)
    rows = db.execute(
        "SELECT id, stars FROM inventory WHERE user_id=? ORDER BY stars ASC LIMIT 3",
        (user["id"],),
    ).fetchall()
    if len(rows) < 3:
        return web.json_response({"ok": False, "error": "Craft uchun kamida 3 ta item kerak"})
    ids = [r["id"] for r in rows]
    total_val = sum(r["stars"] for r in rows)
    crafted_stars = max(5, int(round(total_val * random.uniform(1.15, 1.45))))

    db.execute(f"DELETE FROM inventory WHERE id IN ({','.join('?' for _ in ids)})", ids)
    add_stars(user["id"], crafted_stars)
    db.commit()
    log_hist(user["id"], "craft", "3x_merge", crafted_stars)
    fresh = get_user(user["id"])
    return web.json_response({"ok": True, "amount": crafted_stars, "stars": fresh["stars"]})


async def api_buy_gift(request):
    """Faqat Christmas giftlarini sotib olish mumkin; qolganlari tekin/yopiq."""
    user, body = await auth(request)
    gift = GIFTS.get(str(body.get("gift_id")))
    if not gift:
        return web.json_response({"ok": False, "error": "Gift topilmadi"})
    if not gift.get("christmas"):
        return web.json_response({"ok": False, "error": "Faqat Christmas giftlarini sotib olish mumkin!"})

    pay_with = body.get("pay_with", "stars")
    if pay_with == "coins":
        cur = db.execute(
            "UPDATE users SET coins=coins-? WHERE id=? AND coins>=?",
            (gift["coin_price"], user["id"], gift["coin_price"]),
        )
        db.commit()
        if cur.rowcount == 0:
            return web.json_response({"ok": False, "error": "Coin yetarli emas"})
    else:
        cur = db.execute(
            "UPDATE users SET stars=stars-? WHERE id=? AND stars>=?",
            (gift["stars"], user["id"], gift["stars"]),
        )
        db.commit()
        if cur.rowcount == 0:
            return web.json_response({"ok": False, "error": "Stars yetarli emas"})

    try:
        if bot is None:
            raise RuntimeError("Bot ulanmagan")
        await bot.send_gift(user_id=user["id"], gift_id=gift["id"], text="HadyaX Christmas Gift")
    except Exception as e:
        if pay_with == "coins":
            add_coins(user["id"], gift["coin_price"])
        else:
            add_stars(user["id"], gift["stars"])
        log.error("send_gift xato: %s", e)
        return web.json_response({
            "ok": False,
            "error": "Bot Stars balansi yetarli emas. Mablag' hisobingizga qaytarildi.",
        })

    log_hist(user["id"], "christmas_gift", gift["id"], -gift["stars"])
    fresh = get_user(user["id"])
    return web.json_response({"ok": True, "stars": fresh["stars"], "coins": fresh["coins"]})


async def api_admin_action(request):
    """Admin o'ziga yoki boshqa foydalanuvchiga Stars / Coin yig'ib qo'shishi mumkin."""
    user, body = await auth(request)
    if not is_admin(user.get("username"), user.get("id")):
        raise web.HTTPForbidden()

    target_raw = str(body.get("target", "")).strip()
    u = get_user(user["id"]) if not target_raw or target_raw == "me" else find_user(target_raw)
    if not u:
        return web.json_response({"ok": False, "error": "Foydalanuvchi topilmadi"})

    try:
        amount = int(body.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0

    kind = body.get("kind", "coins")
    if kind == "stars":
        add_stars(u["id"], amount)
        log_hist(u["id"], "admin_stars", "panel", amount)
    else:
        add_coins(u["id"], amount)
        log_hist(u["id"], "admin_coins", "panel", amount)

    fresh = get_user(u["id"])
    return web.json_response({
        "ok": True,
        "stars": fresh["stars"],
        "coins": fresh["coins"],
        "target_name": fresh["username"] or str(fresh["id"]),
    })


def resolve_html_path() -> Path:
    base = Path(__file__).parent
    for p in (base / "webapp" / "index.html", base / "index.html", base / "index (1).html"):
        if p.exists():
            return p
    return base / "webapp" / "index.html"


async def index(_):
    html_file = resolve_html_path()
    if not html_file.exists():
        return web.Response(status=404, text="index.html topilmadi")
    return web.FileResponse(html_file, headers={"Cache-Control": "no-store"})


async def webhook(request: web.Request):
    await setup_runtime()
    if bot is None:
        raise web.HTTPServiceUnavailable(text="BOT_TOKEN kiritilmagan")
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
        web.post("/api/invoice", api_invoice),
        web.post("/api/daily", api_daily),
        web.post("/api/open", api_open),
        web.post("/api/craft", api_craft),
        web.post("/api/buy_gift", api_buy_gift),
        web.post("/api/admin", api_admin_action),
        web.post("/webhook", webhook),
    ])
    return app


async def run(token: str = "", webapp_url: str = "", port: int = 8080):
    await setup_runtime(token=token, webapp_url=webapp_url, configure_menu=True)
    if bot is None:
        raise RuntimeError("BOT_TOKEN topilmadi!")

    app = create_app()
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()

    await bot.delete_webhook(drop_pending_updates=True)
    print(f"\n✅ Bot ishga tushdi: https://t.me/{BOT_USERNAME}\n")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(
        run(
            token=os.getenv("BOT_TOKEN", ""),
            webapp_url=os.getenv("WEBAPP_URL", ""),
            port=int(os.getenv("PORT", "8080")),
        )
    )
