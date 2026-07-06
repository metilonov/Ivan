import asyncio
import json
import os
import random
from pathlib import Path
from typing import Dict, Any, List, Optional

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "players.json"

if not BOT_TOKEN:
    raise RuntimeError("Укажи BOT_TOKEN в файле .env")

DATA_DIR.mkdir(exist_ok=True)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DEFAULT_PLAYER = {
    "money": 100,
    "respect": 0,
    "mood": 50,
    "health": 100,
    "drunk": 0,
    "xp": 0,
    "level": 1,
    "inventory": {
        "🥃 Самогон": 1,
        "🥒 Огурец": 2,
        "🍞 Хлеб": 1,
    },
    "stats": {},
    "achievements": [],
}


def load_db() -> Dict[str, Any]:
    if not DB_PATH.exists():
        return {}
    try:
        return json.loads(DB_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_db(db: Dict[str, Any]) -> None:
    DB_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")


def uid(message: Message) -> str:
    return str(message.from_user.id)


def display_name(message: Message) -> str:
    user = message.from_user
    return user.full_name or user.username or "Игрок"


def ensure_player(message: Message) -> Dict[str, Any]:
    db = load_db()
    user_id = uid(message)
    if user_id not in db:
        db[user_id] = DEFAULT_PLAYER.copy()
        db[user_id]["inventory"] = DEFAULT_PLAYER["inventory"].copy()
        db[user_id]["stats"] = {}
        db[user_id]["achievements"] = []
        db[user_id]["name"] = display_name(message)
    else:
        db[user_id]["name"] = display_name(message)
    save_db(db)
    return db[user_id]


def update_player(message: Message, changes: Dict[str, int], item: Optional[str] = None, item_count: int = 0) -> Dict[str, Any]:
    db = load_db()
    user_id = uid(message)
    if user_id not in db:
        ensure_player(message)
        db = load_db()
    p = db[user_id]
    for key, value in changes.items():
        p[key] = int(p.get(key, 0)) + value
    p["health"] = max(0, min(100, p.get("health", 100)))
    p["mood"] = max(0, min(100, p.get("mood", 50)))
    p["drunk"] = max(0, min(100, p.get("drunk", 0)))
    p["money"] = max(0, p.get("money", 0))
    p["xp"] = max(0, p.get("xp", 0))
    p["level"] = max(1, p["xp"] // 100 + 1)
    if item:
        inv = p.setdefault("inventory", {})
        inv[item] = inv.get(item, 0) + item_count
        if inv[item] <= 0:
            del inv[item]
    save_db(db)
    return p


def add_stat(message: Message, command_name: str) -> None:
    db = load_db()
    user_id = uid(message)
    if user_id not in db:
        ensure_player(message)
        db = load_db()
    stats = db[user_id].setdefault("stats", {})
    stats[command_name] = stats.get(command_name, 0) + 1
    save_db(db)


def target_text(message: Message) -> str:
    parts = (message.text or "").split(maxsplit=1)
    return parts[1] if len(parts) > 1 else "кого-то из толпы"


def random_event() -> Optional[str]:
    events = [
        "🍀 Случайное событие: под лавкой нашлась счастливая монета. +5 уважения.",
        "🥒 Случайное событие: бабушка вынесла банку солёных огурцов.",
        "🍞 Случайное событие: из печи достали свежий хлеб.",
        "🪙 Случайное событие: в траве блеснул старый пятак.",
        "🐈 Случайное событие: деревенский кот унёс кусок сала. Никто не успел возмутиться.",
        "🌧 Случайное событие: начался дождь, все перебрались под навес.",
        "🧙 Случайное событие: странник рассказал секрет удачи. Настроение поднялось.",
    ]
    if random.randint(1, 100) <= 12:
        return random.choice(events)
    return None


def result_block(text: str, p: Dict[str, Any]) -> str:
    event = random_event()
    status = f"\n\n📊 Здоровье: {p['health']} | Настроение: {p['mood']} | Опьянение: {p['drunk']} | Уважение: {p['respect']} | ₽ {p['money']}"
    return text + status + (f"\n\n{event}" if event else "")


COMMANDS: Dict[str, Dict[str, Any]] = {
    # Застолье
    "выпить": {"changes": {"drunk": 12, "mood": 5, "health": -2, "xp": 5}, "item": None, "texts": [
        "🥃 Ты опрокинул гранёный стакан. В избе стало веселее.",
        "🥃 Стакан ушёл одним махом. Кто-то одобрительно кивнул.",
        "🥃 Напиток оказался крепким. Даже печка будто стала теплее.",
    ]},
    "налить": {"changes": {"mood": 3, "respect": 2, "xp": 3}, "texts": ["🥃 Ты разлил по стаканам. Народ оживился.", "🥃 Полные стаканы уже стоят на столе."]},
    "разлить": {"changes": {"mood": 4, "respect": 3, "xp": 3}, "texts": ["🍾 Разлил ровно, не пролив ни капли. Уважение растёт."]},
    "чокнуться": {"changes": {"mood": 5, "respect": 2, "xp": 4}, "texts": ["🥂 Стаканы звонко встретились. За дружбу!", "🥂 Чокнулись так громко, что проснулась кошка."]},
    "тост": {"changes": {"mood": 7, "respect": 4, "xp": 5}, "texts": [
        "🎤 Тост: За избу тёплую, стол полный и друзей верных!",
        "🎤 Тост: Чтобы хлеб не черствел, огурец хрустел, а день был добрым!",
        "🎤 Тост: За тех, кто рядом, и за тех, кто ещё дойдёт до стола!",
    ]},
    "ещё": {"changes": {"drunk": 10, "mood": 4, "health": -2, "xp": 4}, "texts": ["🥃 Кто-то сказал: ‘Ну ещё одну’. И спорить было поздно."]},
    "последняя": {"changes": {"drunk": 8, "mood": 3, "health": -1, "xp": 4}, "texts": ["🥃 Объявлена последняя. В деревне никто не поверил."]},
    "по_первой": {"changes": {"drunk": 8, "mood": 5, "xp": 3}, "texts": ["🥃 Первая пошла для разгона."]},
    "по_второй": {"changes": {"drunk": 10, "mood": 5, "xp": 4}, "texts": ["🥃 Вторая зашла увереннее."]},
    "по_третьей": {"changes": {"drunk": 12, "mood": 6, "health": -2, "xp": 5}, "texts": ["🥃 После третьей разговоры стали громче."]},
    "открыть": {"changes": {"mood": 2, "xp": 2}, "texts": ["🍾 Бутылка открылась с хлопком. Все повернулись."]},
    "понюхать": {"changes": {"mood": 1, "xp": 1}, "texts": ["🤨 Запах говорит: напиток серьёзный.", "😳 Глаза заслезились ещё до первого стакана."]},
    "самогон": {"changes": {"mood": 2, "xp": 4}, "item": "🥃 Самогон", "item_count": 1, "texts": ["⚗️ В погребе нашлась бутылка домашнего самогона."]},
    "медовуха": {"changes": {"mood": 6, "drunk": 6, "xp": 4}, "item": "🍯 Медовуха", "item_count": 1, "texts": ["🍯 Медовуха сладкая, но коварная."]},
    "настойка": {"changes": {"mood": 5, "drunk": 8, "xp": 4}, "item": "🍾 Настойка", "item_count": 1, "texts": ["🍾 Нашлась крепкая ягодная настойка."]},
    "погреб": {"changes": {"mood": 3, "xp": 5}, "item": "🥒 Огурец", "item_count": 1, "texts": ["🕯 Ты спустился в погреб и нашёл банку огурцов.", "🕯 В погребе пахнет деревом, картошкой и тайнами."]},
    "застолье": {"changes": {"mood": 12, "respect": 6, "xp": 8}, "texts": ["🍻 Началось настоящее деревенское застолье."]},
    "пир": {"changes": {"mood": 15, "respect": 8, "health": 5, "xp": 10}, "texts": ["🍽 Сегодня в избе пир горой!"]},
    "посиделки": {"changes": {"mood": 10, "respect": 5, "xp": 6}, "texts": ["🌙 Вечерние посиделки начались у длинного стола."]},

    # Закуска
    "закусить": {"changes": {"drunk": -8, "health": 5, "mood": 4, "xp": 4}, "texts": ["🥒 Огурец хрустнул как надо. Стало легче.", "🍞 Чёрный хлеб и сало спасли положение."]},
    "огурец": {"changes": {"drunk": -5, "health": 2, "xp": 2}, "item": "🥒 Огурец", "item_count": 1, "texts": ["🥒 Солёный огурчик найден и тут же оценён."]},
    "сало": {"changes": {"drunk": -4, "health": 4, "mood": 3, "xp": 3}, "item": "🥓 Сало", "item_count": 1, "texts": ["🥓 Кусок сала с чесноком — сила."]},
    "хлеб": {"changes": {"drunk": -3, "health": 4, "xp": 2}, "item": "🍞 Хлеб", "item_count": 1, "texts": ["🍞 Свежий хлеб пахнет на всю избу."]},
    "лук": {"changes": {"health": 2, "xp": 1}, "item": "🧅 Лук", "item_count": 1, "texts": ["🧅 Лук крепкий. Слёзы сами пошли."]},
    "чеснок": {"changes": {"health": 3, "xp": 1}, "item": "🧄 Чеснок", "item_count": 1, "texts": ["🧄 Чеснок такой мощный, что нечисть обошла деревню стороной."]},
    "борщ": {"changes": {"health": 12, "mood": 5, "drunk": -5, "xp": 5}, "texts": ["🍲 Горячий борщ вернул силы."]},
    "уха": {"changes": {"health": 10, "mood": 4, "xp": 5}, "texts": ["🐟 Уха получилась наваристая."]},
    "пельмени": {"changes": {"health": 10, "mood": 8, "xp": 5}, "texts": ["🥟 Миска пельменей исчезла подозрительно быстро."]},
    "вареники": {"changes": {"health": 8, "mood": 7, "xp": 4}, "texts": ["🥟 Вареники удались мягкие и сытные."]},
    "блины": {"changes": {"health": 6, "mood": 8, "xp": 4}, "texts": ["🥞 Блины с мёдом подняли настроение."]},
    "соленья": {"changes": {"drunk": -6, "health": 3, "xp": 3}, "item": "🥒 Соленья", "item_count": 1, "texts": ["🥒 Достали целую миску солений."]},

    # Юмор
    "анекдот": {"changes": {"mood": 8, "respect": 3, "xp": 5}, "texts": [
        "😂 Анекдот: Пошёл мужик за водой, а вернулся с баяном. Говорит: вода скучная была.",
        "😂 Анекдот: Дед обещал выпить одну. Просто не уточнил, какую по счёту.",
        "😂 Анекдот: Искали топор всей деревней. Нашли у того, кто громче всех искал.",
    ]},
    "байка": {"changes": {"mood": 7, "respect": 4, "xp": 5}, "texts": ["📖 Байка: Дед Пахом так крепко уснул на сеновале, что его приняли за пугало."]},
    "легенда": {"changes": {"mood": 5, "respect": 3, "xp": 5}, "texts": ["🌲 Легенда: у старого дуба по ночам появляется странник. Кто угостит его хлебом — найдёт удачу."]},
    "частушка": {"changes": {"mood": 8, "respect": 2, "xp": 4}, "texts": ["🎶 Эх, гармошка, не молчи, наливай да закуси!"]},
    "пословица": {"changes": {"mood": 3, "xp": 2}, "texts": ["📜 Пословица: Без закуски и веселье не в радость."]},
    "загадка": {"changes": {"mood": 4, "xp": 3}, "texts": ["❓ Загадка: Стоит в погребе, молчит, а всю деревню веселит. Что это?"]},
    "совет_деда": {"changes": {"mood": 5, "respect": 4, "xp": 4}, "texts": ["👴 Совет деда: сначала печь растопи, потом уже геройствуй."]},

    # Деревня
    "лес": {"changes": {"health": -2, "mood": 4, "xp": 7}, "item": "🪵 Дрова", "item_count": 3, "texts": ["🌲 Ты сходил в лес и принёс дрова.", "🌲 В лесу тихо. Только филин смотрит подозрительно."]},
    "дрова": {"changes": {"health": -3, "respect": 3, "xp": 6}, "item": "🪵 Дрова", "item_count": 5, "texts": ["🪓 Нарублено пять добротных поленьев."]},
    "рыбалка": {"changes": {"mood": 5, "xp": 7}, "item": "🐟 Рыба", "item_count": 1, "texts": ["🎣 Поймал рыбу. Не огромную, но честную."]},
    "охота": {"changes": {"health": -4, "respect": 6, "xp": 8}, "item": "🥩 Дичь", "item_count": 1, "texts": ["🏹 Охота прошла удачно. Деревня будет сыта."]},
    "грибы": {"changes": {"mood": 5, "xp": 5}, "item": "🍄 Грибы", "item_count": 2, "texts": ["🍄 Набрал грибов. Главное — не перепутать."]},
    "ягоды": {"changes": {"mood": 4, "health": 2, "xp": 4}, "item": "🫐 Ягоды", "item_count": 2, "texts": ["🫐 В лесу нашлась поляна ягод."]},
    "баня": {"changes": {"health": 20, "mood": 10, "drunk": -10, "xp": 6}, "texts": ["🧖 Баня жаркая. После неё как заново родился."]},
    "печь": {"changes": {"mood": 6, "health": 4, "xp": 3}, "texts": ["🔥 Печь растоплена. В избе стало тепло."]},
    "колодец": {"changes": {"health": 5, "drunk": -4, "xp": 3}, "texts": ["🪣 Набрал холодной воды из колодца."]},
    "сеновал": {"changes": {"health": 8, "mood": 6, "xp": 3}, "texts": ["🌾 На сеновале тихо и пахнет летом."]},
    "сарай": {"changes": {"mood": 2, "xp": 4}, "item": "🔩 Гвоздь", "item_count": 1, "texts": ["🛖 В сарае нашёл старый гвоздь. В хозяйстве пригодится."]},
    "амбар": {"changes": {"mood": 3, "xp": 4}, "item": "🌾 Зерно", "item_count": 2, "texts": ["🌾 В амбаре нашлось немного зерна."]},
    "чердак": {"changes": {"mood": 4, "xp": 5}, "item": "🪙 Старая монета", "item_count": 1, "texts": ["🕯 На чердаке нашлась старая монета."]},
    "курятник": {"changes": {"mood": 2, "xp": 3}, "item": "🥚 Яйцо", "item_count": 1, "texts": ["🐔 В курятнике найдено яйцо."]},
    "коровник": {"changes": {"health": 6, "xp": 4}, "item": "🥛 Молоко", "item_count": 1, "texts": ["🐄 Надоил парного молока."]},
    "пасека": {"changes": {"mood": 5, "xp": 5}, "item": "🍯 Мёд", "item_count": 1, "texts": ["🐝 На пасеке собран свежий мёд."]},
    "огород": {"changes": {"health": -2, "xp": 5}, "item": "🥔 Картошка", "item_count": 3, "texts": ["🥔 Огород дал хороший урожай картошки."]},
    "костёр": {"changes": {"mood": 8, "respect": 3, "xp": 4}, "texts": ["🔥 У костра начались разговоры до утра."]},
    "отоспаться": {"changes": {"health": 25, "drunk": -25, "mood": 5, "xp": 4}, "texts": ["😴 Ты крепко отоспался. Мир снова стал ровным."]},

    # Веселье
    "гармонь": {"changes": {"mood": 10, "respect": 5, "xp": 5}, "texts": ["🪗 Гармонь заиграла, ноги сами пошли в пляс."]},
    "спеть": {"changes": {"mood": 8, "respect": 3, "xp": 4}, "texts": ["🎤 Ты затянул песню. Соседи подхватили."]},
    "плясать": {"changes": {"health": -2, "mood": 12, "respect": 4, "xp": 5}, "texts": ["💃 Пляс пошёл такой, что половицы заскрипели."]},
    "хоровод": {"changes": {"mood": 10, "respect": 4, "xp": 5}, "texts": ["⭕ Хоровод закружился вокруг костра."]},
    "смеяться": {"changes": {"mood": 6, "xp": 3}, "texts": ["😂 Смех пошёл по всей избе."]},

    # Поиск и удача
    "удача": {"changes": {"mood": 3, "xp": 4}, "texts": ["🍀 Ты испытал удачу. День стал чуть интереснее."]},
    "лотерея": {"changes": {"money": random.randint(-20, 80), "xp": 5}, "texts": ["🎲 Лотерея деревенская: результат узнаешь по балансу."]},
    "клад": {"changes": {"money": random.randint(20, 200), "respect": 5, "xp": 8}, "texts": ["💰 Ты копнул у старого дуба и что-то нашёл."]},
    "сундук": {"changes": {"money": random.randint(5, 120), "xp": 6}, "texts": ["📦 Старый сундук скрипнул крышкой."]},
    "тайник": {"changes": {"money": random.randint(10, 100), "xp": 6}, "texts": ["🕳 Тайник под половицей оказался не пуст."]},
}

INTERACTIONS: Dict[str, List[str]] = {
    "подраться": ["🥊 {name} вызвал {target} на кулачный бой. Победителя определила деревенская удача.", "🥊 {name} и {target} устроили махач. Пыль столбом, народ в восторге."],
    "дать_леща": ["👋 {name} отвесил {target} знатного леща. Без злобы, чисто по-деревенски."],
    "махач": ["🥊 {name} и {target} вышли на честный махач. Закончилось ничьей и огурцом на двоих."],
    "щелбан": ["👆 {name} дал щелбан игроку {target}. Звук был убедительный."],
    "подзатыльник": ["✋ {name} дал лёгкий подзатыльник игроку {target}. Для профилактики веселья."],
    "толкнуть": ["🤏 {name} толкнул {target}, но сам чуть не упал."],
    "обнять": ["🤝 {name} крепко обнял {target}. Дружба +10."],
    "пожать_руку": ["🤝 {name} пожал руку {target}. Уважение принято."],
    "угостить": ["🥃 {name} угостил {target}. За дружбу!"],
    "налить_кому": ["🥃 {name} налил игроку {target} полный стакан."],
    "рассмешить": ["😂 {name} так рассмешил {target}, что стол чуть не перевернулся."],
    "похвалить": ["👏 {name} сказал игроку {target}: ‘Вот это человек!’"],
    "подколоть": ["😄 {name} подколол {target}. Все поняли шутку, кроме козы у забора."],
    "уважить": ["🥃 {name} уважил {target} первым стаканом."],
    "брататься": ["🤝 {name} и {target} теперь братья по застолью."],
    "кинуть_огурец": ["🥒 {name} кинул огурец в {target}. Попадание точное, настроение отличное."],
    "облить": ["💦 {name} окатил {target} ведром холодной воды. Все проснулись."],
    "помириться": ["🕊 {name} помирился с {target}. Стол снова единый."],
    "накормить": ["🍞 {name} накормил {target}. Сытый игрок — добрый игрок."],
    "одолжить": ["🪙 {name} одолжил немного денег игроку {target}. Теперь главное — не забыть."],
}

ALIASES = {
    "profile": "профиль",
    "inventory": "инвентарь",
    "top": "топ",
    "help": "help",
    "start": "start",
    "налить": "налить",
    "налить_кому": "налить_кому",
}


def command_from_message(message: Message) -> str:
    text = (message.text or "").strip()
    cmd = text.split()[0].lstrip("/").split("@")[0].lower()
    return ALIASES.get(cmd, cmd)


@dp.message(CommandStart())
async def start(message: Message):
    ensure_player(message)
    await message.answer(
        "🍾 Добро пожаловать в «Симулятор русского: Старая Русь»!\n\n"
        "Ты проснулся в избе. На столе хлеб, огурцы и подозрительно крепкая бутылка.\n\n"
        "Пиши /help, чтобы увидеть команды.\n"
        "Игра 18+. Всё является шуточным игровым сценарием."
    )


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "📜 Команды:\n\n"
        "🥃 Застолье: /выпить /налить /разлить /чокнуться /тост /ещё /последняя /самогон /медовуха /настойка /погреб /застолье /пир /посиделки\n\n"
        "🥒 Закуска: /закусить /огурец /сало /хлеб /лук /чеснок /борщ /уха /пельмени /вареники /блины /соленья\n\n"
        "🌲 Деревня: /лес /дрова /рыбалка /охота /грибы /ягоды /баня /печь /колодец /сеновал /сарай /амбар /чердак /курятник /коровник /пасека /огород /костёр /отоспаться\n\n"
        "😂 Юмор: /анекдот /байка /легенда /частушка /пословица /загадка /совет_деда\n\n"
        "🤝 Игроки: /подраться @user /дать_леща @user /махач @user /обнять @user /угостить @user /похвалить @user /подколоть @user /кинуть_огурец @user /облить @user /помириться @user\n\n"
        "🎒 Профиль: /профиль /инвентарь /топ"
    )


@dp.message(Command("профиль", "profile"))
async def profile(message: Message):
    p = ensure_player(message)
    await message.answer(
        f"👤 Профиль: {display_name(message)}\n\n"
        f"⭐ Уровень: {p['level']}\n"
        f"✨ Опыт: {p['xp']}\n"
        f"❤️ Здоровье: {p['health']}\n"
        f"😄 Настроение: {p['mood']}\n"
        f"🥃 Опьянение: {p['drunk']}\n"
        f"🏅 Уважение: {p['respect']}\n"
        f"💰 Деньги: {p['money']} ₽"
    )


@dp.message(Command("инвентарь", "inventory"))
async def inventory(message: Message):
    p = ensure_player(message)
    inv = p.get("inventory", {})
    if not inv:
        await message.answer("🎒 Инвентарь пуст.")
        return
    lines = [f"{item} ×{count}" for item, count in inv.items()]
    await message.answer("🎒 Инвентарь:\n\n" + "\n".join(lines))


@dp.message(Command("топ", "top"))
async def top(message: Message):
    db = load_db()
    players = sorted(db.values(), key=lambda x: x.get("respect", 0), reverse=True)[:10]
    if not players:
        await message.answer("🏆 Топ пока пуст.")
        return
    lines = []
    for i, p in enumerate(players, 1):
        lines.append(f"{i}. {p.get('name', 'Игрок')} — уважение {p.get('respect', 0)}, уровень {p.get('level', 1)}")
    await message.answer("🏆 Топ деревни:\n\n" + "\n".join(lines))


@dp.message(F.text.startswith("/"))
async def command_router(message: Message):
    cmd = command_from_message(message)
    ensure_player(message)

    if cmd in COMMANDS:
        data = COMMANDS[cmd]
        add_stat(message, cmd)
        p = update_player(
            message,
            data.get("changes", {}),
            item=data.get("item"),
            item_count=data.get("item_count", 0),
        )
        await message.answer(result_block(random.choice(data["texts"]), p))
        return

    if cmd in INTERACTIONS:
        target = target_text(message)
        name = display_name(message)
        add_stat(message, cmd)
        p = update_player(message, {"mood": 5, "respect": 3, "xp": 5})
        template = random.choice(INTERACTIONS[cmd])
        await message.answer(result_block(template.format(name=name, target=target), p))
        return

    drunk_typos = {
        "выпыть": "выпить",
        "закусыть": "закусить",
        "падраца": "подраться",
        "аникдот": "анекдот",
    }
    if cmd in drunk_typos:
        await message.answer(f"🥴 Ты хотел написать /{drunk_typos[cmd]}, но буквы поплыли перед глазами.")
        return

    await message.answer("❓ Такой команды пока нет. Напиши /help")


async def main():
    print("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
