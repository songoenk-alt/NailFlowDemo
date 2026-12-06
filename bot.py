import asyncio
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

# ==========================================
# ЗАГРУЗКА НАСТРОЕК ИЗ .ENV
# ==========================================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Автоматические слоты каждый день с 09:00 до 17:00 с шагом 2 часа
SLOT_HOURS = ["09:00", "11:00", "13:00", "15:00", "17:00"]

# Временное хранилище для демо-режима
BOOKED_SLOTS: Dict[str, dict] = {}


# ==========================================
# СОСТОЯНИЯ (FSM)
# ==========================================
class BookingStates(StatesGroup):
    choosing_slot = State()
    entering_name = State()
    entering_phone = State()


class AdminDemoStates(StatesGroup):
    adding_slot_demo = State()


# ==========================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================
def get_upcoming_days(days_count: int = 3) -> List[str]:
    today = datetime.now().date()
    return [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days_count)]


def format_day_label(date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    weekdays_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    wd = weekdays_ru[dt.weekday()]
    return f"{dt.strftime('%d.%m')} ({wd})"


def get_available_slots() -> List[str]:
    slots: List[str] = []
    for day in get_upcoming_days(days_count=3):
        for hour in SLOT_HOURS:
            key = f"{day} {hour}"
            if key not in BOOKED_SLOTS:
                slots.append(key)
    return slots


def format_slot_human(slot_key: str) -> str:
    date_part, time_part = slot_key.split(" ")
    return f"{format_day_label(date_part)} в {time_part}"


def build_main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💅 Записаться (Демо)")],
            [
                KeyboardButton(text="🛠 Админ-панель (Демо)"),
                KeyboardButton(text="ℹ️ О демо-боте"),
            ],
        ],
        resize_keyboard=True,
    )


def build_slots_kb(slots: List[str]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    row: List[InlineKeyboardButton] = []

    for slot in slots:
        date_part, time_part = slot.split(" ")
        btn_text = f"{format_day_label(date_part)} • {time_part}"
        row.append(InlineKeyboardButton(text=btn_text, callback_data=f"slot:{slot}"))
        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить окошко", callback_data="adm_demo:add")],
            [InlineKeyboardButton(text="🗑 Удалить окошко", callback_data="adm_demo:delete")],
            [InlineKeyboardButton(text="📋 Посмотреть записи", callback_data="adm_demo:list")],
            [InlineKeyboardButton(text="🔄 Сбросить демо-брони", callback_data="adm_demo:reset")],
        ]
    )


def build_delete_slots_kb(slots: List[str]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for slot in slots[:12]:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 {format_slot_human(slot)}",
                    callback_data=f"adm_del_demo:{slot}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Назад в админку", callback_data="adm_demo:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ==========================================
# ХЭНДЛЕРЫ
# ==========================================
dp = Dispatcher(storage=MemoryStorage())


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = (
        "✨ <b>NailFlow Demo — Демо-бот записи клиентов</b>\n\n"
        "Это <b>демонстрационный пример</b> бота для студии маникюра или любого "
        "похожего локального бизнеса (салон, барбершоп, репетитор, массаж).\n\n"
        "Как всё устроено в демо:\n"
        "• Окошки генерируются автоматически каждые 2 часа с <b>09:00 до 17:00</b>.\n"
        "• Можно пройти запись как клиент и увидеть, какое сообщение пришло бы мастеру в личку.\n"
        "• Можно открыть <b>/admin</b> (или кнопку ниже), чтобы посмотреть логику админ-панели.\n\n"
        "<i>Примечание: данные хранятся только в памяти демо-сессии.</i>"
    )
    await message.answer(text, reply_markup=build_main_menu_kb())


@dp.message(F.text == "ℹ️ О демо-боте")
async def info_demo(message: Message) -> None:
    text = (
        "ℹ️ <b>О демонстрационном боте</b>\n\n"
        "Этот бот создан как пример для портфолио заказчикам:\n"
        "1. Клиент выбирает свободное время и оставляет имя + телефон.\n"
        "2. Бот фиксирует запись и показывает пример уведомления для администратора.\n"
        "3. В панели <code>/admin</code> показаны сценарии добавления окошек, удаления через кнопки "
        "и просмотра записей.\n\n"
        "В боевой версии под конкретного заказчика подключается постоянная база данных (SQLite/PostgreSQL), "
        "привязка к реальному Telegram ID мастера, реальное сохранение/удаление слотов и напоминания клиентам."
    )
    await message.answer(text, reply_markup=build_main_menu_kb())


# --- СЦЕНАРИЙ КЛИЕНТА ---
@dp.message(F.text == "💅 Записаться (Демо)")
async def start_booking(message: Message, state: FSMContext) -> None:
    slots = get_available_slots()
    if not slots:
        await message.answer(
            "В текущем демо все окошки уже заняты. Вы можете нажать "
            "<b>«Сбросить демо-брони»</b> в разделе <code>/admin</code>, чтобы протестировать снова.",
            reply_markup=build_main_menu_kb(),
        )
        return

    await state.set_state(BookingStates.choosing_slot)
    await message.answer(
        "Выберите удобное свободное окошко (демо-расписание с 09:00 до 17:00 каждые 2 часа):",
        reply_markup=build_slots_kb(slots),
    )


@dp.callback_query(BookingStates.choosing_slot, F.data == "cancel_booking")
async def cancel_booking_cb(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Запись отменена.")
    await callback.message.answer("Возвращаю в главное меню.", reply_markup=build_main_menu_kb())
    await callback.answer()


@dp.callback_query(BookingStates.choosing_slot, F.data.startswith("slot:"))
async def choose_slot_cb(callback: CallbackQuery, state: FSMContext) -> None:
    slot_key = callback.data.split("slot:", 1)[1]
    available = get_available_slots()

    if slot_key not in available:
        await callback.answer("Это окошко уже занято, выберите другое.", show_alert=True)
        if available:
            await callback.message.edit_reply_markup(reply_markup=build_slots_kb(available))
        return

    await state.update_data(selected_slot=slot_key)
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text(
        f"Вы выбрали окошко: <b>{format_slot_human(slot_key)}</b>\n\n"
        "Как вас зовут? Напишите имя:"
    )
    await callback.answer()


@dp.message(BookingStates.entering_name)
async def process_name(message: Message, state: FSMContext) -> None:
    client_name = (message.text or "").strip()
    if len(client_name) < 2:
        await message.answer("Пожалуйста, введите имя хотя бы из 2 символов.")
        return

    await state.update_data(client_name=client_name)
    await state.set_state(BookingStates.entering_phone)

    phone_kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Отправить мой номер", request_contact=True)],
            [KeyboardButton(text="❌ Отменить запись")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer(
        f"Приятно познакомиться, <b>{client_name}</b>!\n"
        "Теперь введите ваш номер телефона текстом или нажмите кнопку ниже:",
        reply_markup=phone_kb,
    )


@dp.message(BookingStates.entering_phone, F.text == "❌ Отменить запись")
async def cancel_on_phone(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Запись отменена.", reply_markup=build_main_menu_kb())


@dp.message(BookingStates.entering_phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    if message.contact and message.contact.phone_number:
        phone = message.contact.phone_number
    else:
        phone = (message.text or "").strip()

    digits_count = sum(ch.isdigit() for ch in phone)
    if digits_count < 7:
        await message.answer(
            "Похоже на некорректный номер. Введите номер телефона (например, +7 999 123-45-67) "
            "или воспользуйтесь кнопкой «📱 Отправить мой номер»."
        )
        return

    data = await state.get_data()
    slot_key: Optional[str] = data.get("selected_slot")
    client_name: str = data.get("client_name", "Клиент")

    if not slot_key or slot_key in BOOKED_SLOTS:
        await state.clear()
        await message.answer(
            "К сожалению, это окошко уже успели занять. Начните запись заново.",
            reply_markup=build_main_menu_kb(),
        )
        return

    BOOKED_SLOTS[slot_key] = {
        "name": client_name,
        "phone": phone,
        "booked_at": datetime.now().strftime("%d.%m %H:%M"),
    }
    await state.clear()

    human_slot = format_slot_human(slot_key)
    admin_preview_msg = (
        "🔔 <b>Новая запись (пример уведомления для мастера)</b>\n"
        f"📅 Время: <b>{human_slot}</b>\n"
        f"👤 Клиент: <b>{client_name}</b>\n"
        f"📞 Телефон: <code>{phone}</code>"
    )

    final_text = (
        f"✅ Отлично, окошко на <b>{human_slot}</b> занято (в демо-режиме)!\n\n"
        "А если бы вы были администратором, вам бы в личные сообщения "
        "пришло вот такое сообщение:\n\n"
        "────────────────────\n"
        f"{admin_preview_msg}\n"
        "────────────────────"
    )
    await message.answer(final_text, reply_markup=build_main_menu_kb())


# --- СЦЕНАРИЙ АДМИНИСТРАТОРА (ДЕМО) ---
@dp.message(Command("admin"))
@dp.message(F.text == "🛠 Админ-панель (Демо)")
async def cmd_admin_demo(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🛠 <b>Демо-панель администратора</b>\n\n"
        "Выберите действие, чтобы посмотреть, как работает логика управления записью:\n"
        "• <b>Добавить окошко</b> — пример ввода даты и времени\n"
        "• <b>Удалить окошко</b> — выбор слота кнопкой для удаления\n"
        "• <b>Посмотреть записи</b> — список оформленных в демо записей",
        reply_markup=build_admin_menu_kb(),
    )


@dp.callback_query(F.data == "adm_demo:back")
async def admin_back_cb(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "🛠 <b>Демо-панель администратора</b>\n\nВыберите действие:",
        reply_markup=build_admin_menu_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data == "adm_demo:add")
async def admin_add_slot_cb(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminDemoStates.adding_slot_demo)
    await callback.message.edit_text(
        "➕ <b>Добавление окошка (демо-режим)</b>\n\n"
        "В реальном боте вы бы просто отправили дату и время, например:\n"
        "<code>15.12 14:30</code> или <code>2026-12-15 14:30</code>\n\n"
        "Напишите сейчас любое время для проверки — я покажу, как это отработает в демо.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_demo:back")]]
        ),
    )
    await callback.answer()


@dp.message(AdminDemoStates.adding_slot_demo)
async def admin_add_slot_input(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    await state.clear()
    await message.answer(
        f"📌 Вы ввели: <code>{raw}</code>\n\n"
        "В <b>реальном боте</b> это окошко сразу добавилось бы в расписание и стало доступно "
        "клиентам для записи, но сейчас это <b>демо-бот</b> — постоянная база не меняется.",
        reply_markup=build_main_menu_kb(),
    )


@dp.callback_query(F.data == "adm_demo:delete")
async def admin_delete_slot_menu_cb(callback: CallbackQuery) -> None:
    slots = get_available_slots()
    if not slots:
        await callback.message.edit_text(
            "🗑 Свободных окошек для примера сейчас нет.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_demo:back")]]
            ),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        "🗑 <b>Удаление окошка (демо-режим)</b>\n\n"
        "Нажмите на любое время ниже — в реальном боте оно бы удалилось из расписания для клиентов:",
        reply_markup=build_delete_slots_kb(slots),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("adm_del_demo:"))
async def admin_delete_slot_click_cb(callback: CallbackQuery) -> None:
    slot_key = callback.data.split("adm_del_demo:", 1)[1]
    human_slot = format_slot_human(slot_key)
    await callback.message.edit_text(
        f"🗑 Вы нажали удалить: <b>{human_slot}</b>\n\n"
        "В <b>реальном боте</b> это время сразу пропало бы из списка доступных слотов у клиентов, "
        "но в демо-версии расписание остаётся шаблонным.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад в админку", callback_data="adm_demo:back")]]
        ),
    )
    await callback.answer("Демо-действие выполнено")


@dp.callback_query(F.data == "adm_demo:list")
async def admin_list_bookings_cb(callback: CallbackQuery) -> None:
    if not BOOKED_SLOTS:
        text = (
            "📋 <b>Записи клиентов (демо)</b>\n\n"
            "Пока никто не записался в текущей демо-сессии.\n"
            "Нажмите <b>«💅 Записаться (Демо)»</b> и пройдите запись, чтобы увидеть здесь заявку."
        )
    else:
        lines = ["📋 <b>Записи клиентов (демо):</b>\n"]
        for idx, (slot_key, info) in enumerate(sorted(BOOKED_SLOTS.items()), start=1):
            lines.append(
                f"{idx}. <b>{format_slot_human(slot_key)}</b>\n"
                f"   👤 {info['name']} | 📞 <code>{info['phone']}</code>"
            )
        text = "\n".join(lines)

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад в админку", callback_data="adm_demo:back")]]
        ),
    )
    await callback.answer()


@dp.callback_query(F.data == "adm_demo:reset")
async def admin_reset_demo_cb(callback: CallbackQuery) -> None:
    BOOKED_SLOTS.clear()
    await callback.message.edit_text(
        "🔄 Демо-брони очищены. Автоматические окошки (09:00–17:00 каждые 2 часа) снова свободны.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад в админку", callback_data="adm_demo:back")]]
        ),
    )
    await callback.answer("Сброшено")


# ==========================================
# ЗАПУСК
# ==========================================
async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN не найден. Проверь файл .env и переменную BOT_TOKEN.")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())