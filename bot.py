import logging
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatMemberAdministrator, ChatMemberOwner
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler, ChatMemberHandler
from telegram.error import TelegramError

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Токен бота
# Пытаемся получить из environment variable, но если нет - используем хардкод (для теста пользователя)
# В продакшене лучше использовать .env
BOT_TOKEN_ENV = os.getenv("BOT_TOKEN")
# Если переменная окружения не задана, используем токен пользователя для удобства запуска сейчас
BOT_TOKEN = BOT_TOKEN_ENV if BOT_TOKEN_ENV else "YOUR BOT TOKEN"

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не установлен!")

# Файл для хранения настроек каналов
CONFIG_FILE = "channels_config.json"

def load_config():
    """Загрузка конфигурации из файла"""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"channels": {}, "users": {}}

def save_config(config):
    """Сохранение конфигурации в файл"""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

# Глобальная конфигурация
config = load_config()

def get_main_keyboard():
    """Главная клавиатура"""
    keyboard = [
        [InlineKeyboardButton("Подтвердить добавление", callback_data="confirm_channels")],
        [InlineKeyboardButton("Мои каналы", callback_data="my_channels")],
        [InlineKeyboardButton("Помощь", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_channel_keyboard(channel_id):
    """Клавиатура для управления каналом"""
    keyboard = [
        [InlineKeyboardButton("🔗 Изменить ссылку", callback_data=f"setlink_{channel_id}")],
        [InlineKeyboardButton("✏️ Изменить название", callback_data=f"setname_{channel_id}")],
        [InlineKeyboardButton("🔄 Исп. имя канала", callback_data=f"usechannelname_{channel_id}")],
        [InlineKeyboardButton("❌ Удалить канал", callback_data=f"remove_{channel_id}")],
        [InlineKeyboardButton("🔙 Назад", callback_data="my_channels")]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_message = """
<b>Привет! Я KomaruCharge Bot</b>

Я автоматически добавляю подпись к сообщениям в вашем канале.

<b>Как это работает:</b>
1. Добавьте меня в канал как администратора
2. Я автоматически определю ссылку для канала
3. Вместо статической подписи я буду использовать <b>название вашего канала</b> с кликабельной ссылкой

<b>Формат подписи:</b>
<i>Текст сообщения

<a href="ссылка">Название Канала</a></i>
    """
    await update.message.reply_text(
        welcome_message, 
        parse_mode='HTML',
        reply_markup=get_main_keyboard()
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
<b>Помощь по KomaruCharge Bot</b>

<b>Как настроить:</b>
Просто добавьте бота в администраторы канала с правами на "Редактирование сообщений" и "Приглашение пользователей" (для ссылок).

<b>Особенности:</b>
• <b>Название:</b> По умолчанию используется название вашего канала.
• <b>Ссылка:</b> Если канал публичный - username, если частный - бот создаст инвайт-ссылку.
• <b>Кастомизация:</b> Вы можете изменить название и ссылку в меню "Мои каналы".

<b>Команды:</b>
/start - Главное меню
/channels - Список каналов
    """
    await update.message.reply_text(help_text, parse_mode='HTML', reply_markup=get_main_keyboard())

async def channels_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать список каналов"""
    await show_channels(update, context, is_callback=False)

async def show_channels(update: Update, context: ContextTypes.DEFAULT_TYPE, is_callback=True):
    """Показать список каналов пользователя"""
    user_id = str(update.effective_user.id)
    
    if user_id not in config.get("users", {}) or not config["users"][user_id]:
        text = "<b>У вас пока нет подключенных каналов</b>\n\nДобавьте бота в канал как администратора и нажмите 'Подтвердить добавление'"
        keyboard = [[InlineKeyboardButton("Подтвердить добавление", callback_data="confirm_channels")]]
        
        if is_callback:
            await update.callback_query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            await update.message.reply_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return
    
    text = "<b>Ваши подключенные каналы:</b>\n\n"
    keyboard = []
    
    found_any = False
    for channel_id in config["users"][user_id]:
        if channel_id in config["channels"]:
            found_any = True
            channel_data = config["channels"][channel_id]
            title = channel_data.get("title", "Неизвестный канал")
            link = channel_data.get("link", "t.me/KomaruChargee")
            text += f"<b>{title}</b>\nСсылка: <code>{link}</code>\n\n"
            keyboard.append([InlineKeyboardButton(f"{title}", callback_data=f"channel_{channel_id}")])
    
    if not found_any:
        config["users"][user_id] = [] # clean up
        text = "<b>У вас пока нет подключенных каналов</b>"
    
    keyboard.append([InlineKeyboardButton("Подтвердить добавление", callback_data="confirm_channels")])
    keyboard.append([InlineKeyboardButton("Назад", callback_data="back_main")])
    
    if is_callback:
        await update.callback_query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))

async def confirm_channels(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение добавления - проверка где бот является админом"""
    query = update.callback_query
    await query.answer()
    
    user_id = str(update.effective_user.id)
    
    await query.edit_message_text(
        "<b>Проверяю каналы...</b>\n\nПожалуйста, подождите...",
        parse_mode='HTML'
    )
    
    # Получаем список обновлений для поиска каналов
    bot = context.bot
    found_channels = []
    
    # Проверяем уже добавленные каналы
    if user_id in config.get("users", {}):
        for channel_id in config["users"][user_id]:
            try:
                chat = await bot.get_chat(int(channel_id))
                bot_member = await bot.get_chat_member(int(channel_id), bot.id)
                
                if isinstance(bot_member, (ChatMemberAdministrator, ChatMemberOwner)):
                    if hasattr(bot_member, 'can_edit_messages') and bot_member.can_edit_messages:
                        found_channels.append({
                            "id": channel_id,
                            "title": chat.title,
                            "username": chat.username
                        })
            except Exception as e:
                logger.error(f"Ошибка проверки канала {channel_id}: {e}")
    
    if not found_channels:
        text = """
<b>Каналы не найдены</b>

Чтобы подключить канал:
1. Добавьте меня (@KomaruChargeBot) в администраторы вашего канала
2. Дайте мне права на <b>редактирование сообщений</b>
3. Напишите что-нибудь в канале
4. Нажмите "Подтвердить" снова

<b>Важно:</b> После добавления бота в канал, отправьте любое сообщение в канал, чтобы я мог его обнаружить.
        """
        keyboard = [
            [InlineKeyboardButton("Попробовать снова", callback_data="confirm_channels")],
            [InlineKeyboardButton("Назад", callback_data="back_main")]
        ]
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return
    
    text = f"<b>Найдено каналов: {len(found_channels)}</b>\n\n"
    
    for ch in found_channels:
        text += f"<b>{ch['title']}</b>\n"
    
    text += "\nВсе каналы подключены и готовы к работе!"
    
    keyboard = [
        [InlineKeyboardButton("Мои каналы", callback_data="my_channels")],
        [InlineKeyboardButton("Назад", callback_data="back_main")]
    ]
    
    await query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    data = query.data
    
    if data == "confirm_channels":
        await confirm_channels(update, context)
        
    elif data == "my_channels":
        await query.answer()
        await show_channels(update, context, is_callback=True)
        
    elif data == "help":
        await query.answer()
        help_text = """
<b>Помощь по KomaruCharge Bot</b>

<b>Как настроить:</b>
1. Добавьте бота в администраторы канала
2. Дайте права на редактирование сообщений
3. Нажмите "Подтвердить добавление"

<b>Команды:</b>
/start - Главное меню
/channels - Список каналов
/help - Эта справка
        """
        keyboard = [[InlineKeyboardButton("Назад", callback_data="back_main")]]
        await query.edit_message_text(help_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif data == "back_main":
        await query.answer()
        welcome_message = """
<b>KomaruCharge Bot</b>

Я автоматически добавляю подпись к сообщениям в вашем канале.

Выберите действие:
        """
        await query.edit_message_text(welcome_message, parse_mode='HTML', reply_markup=get_main_keyboard())
        
    elif data.startswith("channel_"):
        await query.answer()
        channel_id = data.replace("channel_", "")
        
        if channel_id in config["channels"]:
            channel_data = config["channels"][channel_id]
            title = channel_data.get('title', 'Канал')
            link = channel_data.get('link', 't.me/KomaruChargee')
            name = channel_data.get('name', 'KomaruCharge')
            
            # Если name == $channel_title, то показываем что используется имя канала
            display_name = title if name == "$channel_title" else name
            
            text = f"""
<b>📢 Настройки канала: {title}</b>

✏️ <b>Название в подписи:</b> {display_name} {"(Авто)" if name == "$channel_title" else ""}
🔗 <b>Ссылка:</b> <code>{link}</code>

Выберите действие:
            """
            context.user_data['editing_channel'] = channel_id
            
            # Сброс старых состояний
            if 'waiting_link' in context.user_data: del context.user_data['waiting_link']
            if 'waiting_name' in context.user_data: del context.user_data['waiting_name']
            
            await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_channel_keyboard(channel_id))
        
    elif data.startswith("setlink_"):
        await query.answer()
        channel_id = data.replace("setlink_", "")
        context.user_data['waiting_link'] = channel_id
        if 'waiting_name' in context.user_data: del context.user_data['waiting_name']
        
        text = """
<b>🔗 Изменение ссылки</b>

Отправьте новую ссылку для подписи.
Например: <code>t.me/MyChannel</code>
        """
        keyboard = [[InlineKeyboardButton("Отмена", callback_data=f"channel_{channel_id}")]]
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))

    elif data.startswith("setname_"):
        await query.answer()
        channel_id = data.replace("setname_", "")
        context.user_data['waiting_name'] = channel_id
        if 'waiting_link' in context.user_data: del context.user_data['waiting_link']
        
        text = """
<b>✏️ Изменение названия</b>

Отправьте текст, который будет отображаться в подписи.
Это слово будет кликабельным.

Пример: <code>Мой Канал</code>
        """
        keyboard = [[InlineKeyboardButton("Отмена", callback_data=f"channel_{channel_id}")]]
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))

    elif data.startswith("usechannelname_"):
        await query.answer()
        channel_id = data.replace("usechannelname_", "")
        
        if channel_id in config["channels"]:
            config["channels"][channel_id]["name"] = "$channel_title"
            save_config(config)
            
            channel_data = config["channels"][channel_id]
            title = channel_data.get('title', 'Канал')
            link = channel_data.get('link', 't.me/KomaruChargee')
            
            text = f"""
<b>📢 Настройки канала: {title}</b>

✏️ <b>Название в подписи:</b> {title} (Авто)
🔗 <b>Ссылка:</b> <code>{link}</code>

Выберите действие:
            """
            await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_channel_keyboard(channel_id))
        
    elif data.startswith("remove_"):
        await query.answer()
        channel_id = data.replace("remove_", "")
        user_id = str(update.effective_user.id)
        
        # Удаляем канал
        if user_id in config["users"] and channel_id in config["users"][user_id]:
            config["users"][user_id].remove(channel_id)
        if channel_id in config["channels"]:
            del config["channels"][channel_id]
        
        save_config(config)
        
        await query.edit_message_text(
            "<b>Канал удален!</b>",
            parse_mode='HTML',
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Мои каналы", callback_data="my_channels")]])
        )

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений (для изменения ссылки)"""
    
    if 'waiting_link' in context.user_data:
        channel_id = context.user_data['waiting_link']
        new_link = update.message.text.strip()
        
        if channel_id in config["channels"]:
            config["channels"][channel_id]["link"] = new_link
            save_config(config)
            
            del context.user_data['waiting_link']
            
            await update.message.reply_text(
                f"<b>✅ Ссылка обновлена!</b>\n\nНовая ссылка: <code>{new_link}</code>",
                parse_mode='HTML',
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Вернуться к каналу", callback_data=f"channel_{channel_id}")]])
            )
        else:
            await update.message.reply_text("Ошибка: канал не найден", reply_markup=get_main_keyboard())

    elif 'waiting_name' in context.user_data:
        channel_id = context.user_data['waiting_name']
        new_name = update.message.text.strip()
        
        if channel_id in config["channels"]:
            config["channels"][channel_id]["name"] = new_name
            save_config(config)
            del context.user_data['waiting_name']
            
            await update.message.reply_text(
                f"<b>✅ Название обновлено!</b>\n\nНовое название: <b>{new_name}</b>",
                parse_mode='HTML',
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Вернуться к каналу", callback_data=f"channel_{channel_id}")]])
            )
        else:
             await update.message.reply_text("Ошибка: канал не найден", reply_markup=get_main_keyboard())

    else:
        # Игнорируем обычный текст в ЛС если мы ничего не ждем
        # или отправляем приветствие
        if update.message.chat.type == 'private':
             await update.message.reply_text(
                "Используйте /start для начала работы",
                reply_markup=get_main_keyboard()
            )

async def handle_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка новых сообщений в канале - автоматическое добавление подписи"""
    if not update.channel_post:
        return
    
    message = update.channel_post
    channel_id = str(message.chat.id)
    channel_title = message.chat.title
    channel_username = message.chat.username
    
    # Автоматически добавляем канал в конфигурацию если его еще нет
    if channel_id not in config["channels"]:
        # Логика определения ссылки при первичной инициализации
        link = "t.me/KomaruChargee"
        if channel_username:
            link = f"t.me/{channel_username}"
        
        config["channels"][channel_id] = {
            "title": channel_title,
            "username": channel_username,
            "link": link,
            "name": "$channel_title", # По умолчанию используем название канала
            "enabled": True
        }
        save_config(config)
    
    channel_config = config["channels"][channel_id]
    
    if not channel_config.get("enabled", True):
        return
    
    # Обновляем заголовок канала в конфиге
    if channel_config.get("title") != channel_title:
        channel_config["title"] = channel_title
        save_config(config)
    
    # Получаем текст сообщения
    original_text = message.text or message.caption
    
    if not original_text:
        return
    
    # Определяем имя для подписи
    config_name = channel_config.get("name", "$channel_title")
    signature_name = channel_title if config_name == "$channel_title" else config_name
        
    # Проверка на наличие подписи (чтобы не дублировать)
    # Ищем, есть ли уже в тексте ссылка с таким же названием
    if f">{signature_name}</a>" in original_text:
         return

    # Логика получения ссылки (самая важная часть!)
    current_link = channel_config.get('link')
    
    # Если ссылка не задана или это старая дефолтная ссылка, пробуем обновить
    if not current_link or current_link == "t.me/KomaruChargee":
        if channel_username:
             current_link = f"t.me/{channel_username}"
        else:
            # Если нет username (частный канал), пытаемся получить инвайт-ссылку
            try:
                # Пробуем получить первичную ссылку
                invite_link = await context.bot.export_chat_invite_link(message.chat.id)
                current_link = invite_link
            except Exception as e:
                logger.error(f"Не удалось получить инвайт ссылку для {channel_title}: {e}")
                current_link = "t.me/KomaruChargee" # Fallback
        
        # Сохраняем обновленную ссылку
        channel_config['link'] = current_link
        save_config(config)

    # Приводим ссылку к полному виду
    final_link = current_link
    if not final_link.startswith('http'):
        final_link = f"https://{final_link}"
    
    # Формируем текст
    new_text = f"{original_text}\n\n<a href=\"{final_link}\">{signature_name}</a>"
    
    try:
        if message.text:
            await message.edit_text(new_text, parse_mode='HTML', disable_web_page_preview=True)
        elif message.caption:
            await message.edit_caption(new_text, parse_mode='HTML', parse_mode_caption='HTML')
        logger.info(f"Подпись добавлена в канале: {channel_title} -> {signature_name}")
    except TelegramError as e:
        logger.error(f"Ошибка при редактировании сообщения: {e}")

async def handle_my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка изменения статуса бота в чате (добавление/удаление из админов)"""
    my_chat_member = update.my_chat_member
    
    if not my_chat_member:
        return
    
    chat = my_chat_member.chat
    new_member = my_chat_member.new_chat_member
    from_user = my_chat_member.from_user
    
    # Только для каналов
    if chat.type != 'channel':
        return
    
    channel_id = str(chat.id)
    user_id = str(from_user.id)
    
    # Если бот стал администратором
    if isinstance(new_member, (ChatMemberAdministrator, ChatMemberOwner)):
        can_edit = False
        if isinstance(new_member, ChatMemberAdministrator):
            can_edit = new_member.can_edit_messages
        elif isinstance(new_member, ChatMemberOwner):
            can_edit = True
        
        if can_edit:
            # Определяем ссылку
            link = "t.me/KomaruChargee"
            if chat.username:
                link = f"t.me/{chat.username}"
            else:
                try:
                    invite_link = await context.bot.export_chat_invite_link(chat.id)
                    link = invite_link
                except Exception as e:
                    logger.error(f"Не удалось получить инвайт ссылку: {e}")

            # Сохраняем/обновляем канал
            config["channels"][channel_id] = {
                "title": chat.title,
                "username": chat.username,
                "link": link,
                "name": "$channel_title", # По умолчанию используем название
                "enabled": True,
                "added_by": user_id
            }
            
            if user_id not in config["users"]:
                config["users"][user_id] = []
            
            if channel_id not in config["users"][user_id]:
                config["users"][user_id].append(channel_id)
            
            save_config(config)
            logger.info(f"Бот добавлен как админ в канал: {chat.title}")
            
            try:
                await context.bot.send_message(
                    chat_id=int(user_id),
                    text=f"<b>✅ Канал подключен!</b>\n\n"
                         f"Канал: <b>{chat.title}</b>\n"
                         f"Ссылка: <code>{link}</code>\n"
                         f"Имя подписи: <b>{chat.title}</b> (авто)\n\n"
                         f"Теперь вы можете настроить подпись через меню 'Мои каналы'.",
                    parse_mode='HTML',
                    reply_markup=get_main_keyboard()
                )
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление пользователю: {e}")
    
    # Если бот удален
    elif new_member.status in ['left', 'kicked', 'member']:
        if channel_id in config["channels"]:
            del config["channels"][channel_id]
        
        for uid in config["users"]:
            if channel_id in config["users"][uid]:
                config["users"][uid].remove(channel_id)
        
        save_config(config)
        logger.info(f"Бот удален из канала: {chat.title}")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}")

def main():
    """Основная функция запуска бота"""
    # Инициализируем конфигурацию
    if "channels" not in config:
        config["channels"] = {}
    if "users" not in config:
        config["users"] = {}
    save_config(config)
    
    # Создаём приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Добавляем обработчики
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('help', help_command))
    application.add_handler(CommandHandler('channels', channels_command))
    
    # Обработчик кнопок
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Обработчик текстовых сообщений (важно: фильтр должен исключать команды)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, handle_text_message))
    
    # Обработчик сообщений в канале
    application.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POST, handle_channel_post))
    
    # Обработчик изменения статуса бота
    application.add_handler(ChatMemberHandler(handle_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    print("KomaruCharge Bot запущен!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
