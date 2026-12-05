import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, ReplyKeyboardRemove
from aiogram.utils.keyboard import InlineKeyboardBuilder
import requests

# ===== ТВОИ ДАННЫЕ =====
BOT_TOKEN = "8629870590:AAEJjIcN1tkLBVanFqd75oCfkFIV4VCb4FQ"
BIGPAY_API_KEY = "sk_live_cb2c48da8ff6d88d116a3ca31fe5b5ff58a016008f953242"
# =======================

BIGPAY_BASE = "https://bigpay24.com/api"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class Form(StatesGroup):
    amount = State()
    period = State()
    phone = State()

def create_subscription(amount, interval, customer_id, phone, description):
    url = f"{BIGPAY_BASE}/v1/create_subscription"
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": BIGPAY_API_KEY,
    }
    data = {
        "amount": float(amount),
        "currency": "RUB",
        "interval": interval,
        "interval_count": 1,
        "customer_id": str(customer_id),
        "customer_phone": phone,
        "description": description
    }
    try:
        r = requests.post(url, headers=headers, json=data, timeout=30)
        return r.status_code, r.json()
    except Exception as e:
        return 0, {"error": str(e)}

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Привет!\n\n"
        "Я создаю подписку с автоматическим списанием.\n\n"
        "Введите сумму, которая будет списываться (в рублях):\n"
        "Например: <b>2000</b>",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove()
    )
    await state.set_state(Form.amount)

@dp.message(Form.amount)
async def get_amount(message: Message, state: FSMContext):
    text = message.text.replace(",", ".").strip()
    try:
        amount = float(text)
        if amount < 10:
            await message.answer("Сумма должна быть больше 10 рублей. Попробуйте ещё раз:")
            return
    except:
        await message.answer("Пожалуйста, введите только число. Например: 2000")
        return

    await state.update_data(amount=amount)

    builder = InlineKeyboardBuilder()
    builder.button(text="Каждый день", callback_data="period_day")
    builder.button(text="Каждую неделю", callback_data="period_week")
    builder.button(text="Каждый месяц", callback_data="period_month")
    builder.adjust(1)

    await message.answer(
        f"Сумма: <b>{amount} ₽</b>\n\nВыберите, как часто списывать:",
        parse_mode="HTML",
        reply_markup=builder.as_markup()
    )
    await state.set_state(Form.period)

@dp.callback_query(F.data.startswith("period_"))
async def get_period(callback, state: FSMContext):
    period = callback.data.replace("period_", "")
    await state.update_data(period=period)

    period_text = {
        "day": "каждый день",
        "week": "каждую неделю",
        "month": "каждый месяц"
    }[period]

    await callback.message.edit_text(
        f"Период: <b>{period_text}</b>\n\n"
        "Теперь введите номер телефона плательщика\n"
        "в формате <b>79XXXXXXXXX</b>\n\n"
        "Пример: 79001234567",
        parse_mode="HTML"
    )
    await state.set_state(Form.phone)
    await callback.answer()

@dp.message(Form.phone)
async def get_phone(message: Message, state: FSMContext):
    phone = message.text.strip().replace("+", "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "")

    if not (phone.isdigit() and len(phone) == 11 and phone.startswith("7")):
        await message.answer(
            "Неверный формат номера.\n"
            "Нужно именно 11 цифр, начиная с 7.\n"
            "Пример: 79001234567\n\nПопробуйте ещё раз:"
        )
        return

    data = await state.get_data()
    amount = data["amount"]
    period = data["period"]

    period_text = {
        "day": "день",
        "week": "неделю",
        "month": "месяц"
    }[period]

    await message.answer("⏳ Создаю подписку, подождите...")

    status, response = create_subscription(
        amount=amount,
        interval=period,
        customer_id=message.from_user.id,
        phone=phone,
        description=f"Подписка {amount}₽ / {period_text} (TG {message.from_user.id})"
    )

    if status not in (200, 201):
        error_text = response.get("message") or response.get("errors") or str(response)
        await message.answer(
            f"❌ Не удалось создать подписку.\n\n"
            f"Ошибка от BigPay:\n<code>{error_text}</code>\n\n"
            f"Частые причины:\n"
            f"• Подписки ещё не включены администратором BigPay\n"
            f"• Неверный API-ключ\n"
            f"• Магазин не активен",
            parse_mode="HTML"
        )
        await state.clear()
        return

    subscription_id = response.get("subscription_id") or response.get("id") or "—"
    paylink = response.get("paylink")

    if paylink and not str(paylink).startswith("http"):
        paylink = "https://bigpay24.com" + paylink

    text = (
        f"✅ <b>Подписка успешно создана!</b>\n\n"
        f"💰 Сумма: <b>{amount} ₽</b>\n"
        f"🔄 Списание: каждый {period_text}\n"
        f"🆔 ID: <code>{subscription_id}</code>\n\n"
        f"👉 Перейдите по ссылке, оплатите и подтвердите привязку в банке:\n\n"
        f"{paylink}"
    )

    await message.answer(text, parse_mode="HTML", disable_web_page_preview=True)
    await state.clear()

@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear
    ()
    await message.answer("Отменено. Напишите /start чтобы начать заново.")

async def main():
    logging.basicConfig(level=logging.INFO)
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
