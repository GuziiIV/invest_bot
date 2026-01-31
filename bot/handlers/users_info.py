import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from aiogram import Bot, Dispatcher, types
from aiogram.dispatcher import FSMContext
from aiogram.types import Message
from bot.states import InvestmentGoal
from services.llm import LLM
from services.stt import STT
from bot.entities import GoalProfile
from portfolio.portfolio_optimizer import PortfolioOptimizer
# from services.rag import rag_explain
from bot.config import config
from pathlib import Path


llm = LLM()
stt =  STT()
DB_URL = config["DB_URL"] 
optimizer = PortfolioOptimizer(DB_URL)  

async def cmd_start(message, state):  
    await state.finish()  
    await message.answer(
        "Привет! Этот Бот - Ваш персональный помощник в сфере инвестиций\n\n"
        "Опишите Вашу цель, сумму начального капитала, желаемый результат и период, за который хотите его добиться, напримпер:\n"
        "• 'Хочу квартиру за 15млн через 7 лет, сейчас мои сбережения составляют 2млн рублей'\n"
        "• 'У меня есть 300 тысяч рублей, хочу накопить детям на образование 5млн за 10 лет'\n"
        "• 'У меня 2млн, хочу 15млн через 2 года'\n"
        "Вы также можете поделиться Вашими предпочтениям в приобретении активов для персонализации Вашего портфеля"
    )
    await InvestmentGoal.waiting_goal.set()

async def message_to_text(message):
    if message.text:
        return message.text
    if message.content_type == types.ContentType.VOICE:
        file_id = message.voice.file_id
    elif message.content_type == types.ContentType.AUDIO:
        file_id = message.audio.file_id
    elif message.content_type == types.ContentType.DOCUMENT:
        file_id = message.document.file_id
    else:
        await message.reply("Формат документа не поддерживается")
        return

    file = await message.bot.get_file(file_id)
    file_path = file.file_path
    file_on_disk = Path("./services/resources/.messages", f"{file_id}.tmp")
    await message.bot.download_file(file_path, destination=file_on_disk)
    await message.reply(f"Аудио получено, идет обработка")

    text = stt.audio_to_text(file_on_disk)
    os.remove(file_on_disk)
    await message.answer(f"Вот твой текст:\n{text}") # для отладки
    return text


def is_profile_complete(profile):
    return (profile and 
            profile.goal and 
            profile.target_amount and 
            profile.term_years and 
            profile.risk_level and 
            profile.initial_amount is not None)



async def process_input(message, state): # , bot
    
    user_input = await message_to_text(message)
    if not user_input:
        return f"Ошибка обработки ввода"
    
    data = await state.get_data()
    profile = data.get('profile')
    
    if not profile:
        profile = llm.parse_profile(user_input)
    else:
        state_name = (await state.get_state() or "").split(':')[-1]
        context_map = {
            'waiting_goal': 'цель',
            'waiting_target_amount': 'целевая сумма',
            'waiting_term_years': 'срок',
            'waiting_risk_level': 'риск',
            'waiting_initial_amount': 'капитал'
        }
        context = context_map.get(state_name, 'данные')
        profile = llm.update_profile(profile, f"{context} {user_input}")
    
    # data['profile'] = profile
    data['profile'] = profile.model_dump()
    await state.update_data(data)
    
    if is_profile_complete(profile):
        await InvestmentGoal.ready_portfolio.set()
        await message.answer(
            f"*ПРОФИЛЬ ГОТОВ!*\n\n"
            f"**Итог:**\n"
            f"• {profile.goal.title()}\n"
            f"• {profile.target_amount:,.0f} {profile.currency or '₽'}\n"
            f"• {profile.term_years} лет\n"
            f"• {profile.risk_display}\n"
            f"• {profile.initial_amount:,.0f} + {profile.monthly_contribution:,.0f}/мес\n\n"
            f"Рассчитываем рекомендации..."
            , parse_mode='Markdown'
        )
        await show_portfolio(message, state)  
        return
    
    await ask_missing_fields(message, state)

async def ask_missing_fields(message, state):
    data = await state.get_data()
    profile_dict = data.get('profile')

    if not profile_dict:
        profile = None
    else:
        profile = GoalProfile.model_validate(profile_dict)
    
    # Цель
    if not profile or not profile.goal:
        await message.answer(
            "*Какая цель инвестиций?*\n\n"
            "• Квартира • Машина • Образование\n"
            "• Пенсия • Пассивный доход • Другое",
            parse_mode='Markdown'
        )
        await InvestmentGoal.waiting_goal.set()
        return
    
    # Целевая сумма
    if not profile.target_amount:
        await message.answer(
            f"*{profile.goal.title()}*\n\n"
            "*Какая целевая сумма?*\n\n"
            "• *10млн* • *5млрд* • *500к*",
            parse_mode='Markdown'
        )
        await InvestmentGoal.waiting_target_amount.set()
        return
    
    # Срок
    if not profile.term_years:
        await message.answer(
            f"*{profile.goal.title()}*\n"
            f"*{profile.target_amount:,.0f} {profile.currency or ''}*\n\n"
            "*За сколько лет?*\n\n"
            "• *7 лет* • *10 лет* • *3 года*",
            parse_mode='Markdown'
        )
        await InvestmentGoal.waiting_term_years.set()
        return
    
    # Риск
    if not profile.risk_level:
        await message.answer(
            f"*{profile.goal}*\n"
            f"*{profile.target_amount:,.0f}*\n"
            f"*{profile.term_years} лет*\n\n"
            "*Уровень риска?*\n\n"
            "• *conservative* (консервативный)\n"
            "• *moderate* (умеренный)\n"
            "• *aggressive* (агрессивный)",
            parse_mode='Markdown'
        )
        await InvestmentGoal.waiting_risk_level.set()
        return
    
    # Начальный капитал
    if profile.initial_amount is None or profile.initial_amount == 0:
        await message.answer(
            f"*{profile.goal.title()}*\n"
            f"*{profile.target_amount:,.0f}*\n"
            f"*{profile.term_years} лет*\n"
            f"*{profile.risk_display}*\n\n"
            "*Каков Ваш начальный капитал?*\n\n"
            "• *2млн* • *500к* • *0*",
            parse_mode='Markdown'
        )
        await InvestmentGoal.waiting_initial_amount.set()
        return


async def cmd_cancel(message, state):
    await state.finish()
    await message.answer("Процесс отменен. /start для начала!")



async def show_portfolio(message, state):
    data = await state.get_data()
    profile_dict = data.get('profile')
    
    if not profile_dict:
        await message.answer("Профиль не найден. Начните заново: /start")
        await state.finish()
        return
    
    # profile = GoalProfile(**profile_dict)
    profile = GoalProfile.model_validate(data['profile'])
    
    try:
        await message.answer(
            "*Рассчитываем оптимальный портфель*\n\n",
            parse_mode='Markdown'
        )
        
        # portfolio = optimizer.build_portfolio(profile, model_type='bayesian')
        portfolio_data = data.get('portfolio')
        if not portfolio_data:
            portfolio = optimizer.build_portfolio(profile, model_type='bayesian')
            data['portfolio'] = portfolio  
            await state.update_data(data)
        else:
            portfolio = portfolio_data

        table_lines = []
        total_weight = 0
        
        for asset in portfolio.allocations[:10]:
            weight_pct = asset.weight * 100
            total_weight += weight_pct
            table_lines.append(
                f"`{asset.ticker:<6}` "
                f"{weight_pct:>5.1f}% "
                f"{asset.expected_return:>5.1f}% "
                f"{asset.volatility:>6.1f}%  "
                f"{asset.sector:<10}`"
            )
        
        table_lines.append(
            f"`{'─'*60}`\n"
            f"`ИТОГО{'':>15}` "
            f"{total_weight:>5.1f}% | "
            f"{portfolio.summary.total_return:>5.1f}% | "
            f"{portfolio.summary.total_risk:>6.1f}%`"
        )
        
        table_text = "\n".join(table_lines)
        
        main_text = (
            f"*{profile.goal.title()} — ОПТИМАЛЬНЫЙ ПОРТФЕЛЬ*\n\n"
            
            f"**РАСЧЁТНЫЕ МЕТРИКИ:**\n"
            f"• *Доходность:* **{portfolio.summary.total_return:.1f}%**\n"
            f"• *Волатильность:* **{portfolio.summary.total_risk:.1f}%**\n"
            f"• *Коэффициент Шарпа:* **{portfolio.summary.sharpe_ratio:.2f}**\n\n"
            
            f"** ПАРАМЕТРЫ ИНВЕСТИЦИЙ:**\n"
            f"• *Цель:* **{profile.target_amount:,.0f}₽**\n"
            f"• *С инфляцией:* **{portfolio.inflation_adjusted_target:,.0f}₽**\n"
            f"• *Срок:* **{profile.term_years} лет**\n"
            f"• *Риск:* **{profile.risk_display}**\n"
            f"• *Капитал:* **{profile.initial_amount:,.0f}₽**\n\n"
            
            f"{table_text}\n\n"
            
            f"**МОДЕЛЬ:** `{portfolio.model_used.upper()}`\n"
        )
        
        await message.answer(main_text, parse_mode='Markdown')
        
        await message.answer("*Генерируем персональное объяснение*")
        explanation = await llm.explain_portfolio(profile=profile, portfolio=portfolio)
        await message.answer(f"*ПОЧЕМУ РЕКОМЕНДУЕМ ИМЕННО ТАК?*\n\n{explanation}", parse_mode='Markdown')
        
        await state.finish()
        await message.answer("*Портфель готов к реализации!*\n🔄 /start — новый расчет")
        
    except ValueError as e:
        await message.answer(
            f"*Ошибка данных:*\n"
            f"```{str(e)}```\n\n",
            parse_mode='Markdown'
        )
    except Exception as e:
        await message.answer(
            f"*Ошибка оптимизации:*\n"
            f"```{str(e)[:150]}```\n\n",
            parse_mode='Markdown'
        )
        await state.finish()

# Регистрация
def register_user_info_handlers(dp):
    dp.register_message_handler(
        process_input,
        content_types=['text', 'voice'],
        state=[
            InvestmentGoal.waiting_goal,
            InvestmentGoal.waiting_target_amount,
            InvestmentGoal.waiting_term_years,
            InvestmentGoal.waiting_risk_level,
            InvestmentGoal.waiting_initial_amount
        ]
    )
    dp.register_message_handler(cmd_cancel, commands=['cancel'], state="*")
    dp.register_message_handler(
        show_portfolio,
        commands=['portfolio'],
        state=InvestmentGoal.ready_portfolio  
    )
    dp.register_message_handler(cmd_start, commands=['start'])




