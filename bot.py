import vk_api
from vk_api.longpoll import VkLongPoll, VkEventType
from vk_api.utils import get_random_id
from vk_api.upload import VkUpload
import database
import config
import time
import requests
import os
import json

# Инициализация базы данных
database.init_db()

# Авторизация бота
vk_session = vk_api.VkApi(token=config.VK_TOKEN)
vk = vk_session.get_api()
longpoll = VkLongPoll(vk_session)
upload = VkUpload(vk_session)

# Словарь для хранения текущего шага диалога
user_steps = {}

# ID администратора и группы из конфига
ADMIN_ID = config.ADMIN_ID
GROUP_ID = config.GROUP_ID

def send_message(user_id, message, attachment=None, keyboard=None):
    """Отправляет сообщение пользователю"""
    params = {
        'user_id': user_id,
        'message': message,
        'random_id': get_random_id()
    }
    if attachment:
        params['attachment'] = attachment
    if keyboard:
        params['keyboard'] = keyboard
    
    vk.method('messages.send', params)

def get_user_name(user_id):
    """Получает имя пользователя по ID"""
    try:
        user = vk.method('users.get', {'user_ids': user_id})
        return f"{user[0]['first_name']} {user[0]['last_name']}"
    except:
        return "Неизвестный пользователь"

def download_photo_from_attachment(photo_data):
    """Скачивает фото из вложения"""
    try:
        # Получаем URL фото максимального размера
        sizes = photo_data['sizes']
        max_size = max(sizes, key=lambda x: x.get('height', 0) * x.get('width', 0))
        photo_url = max_size['url']
        
        # Скачиваем фото
        response = requests.get(photo_url)
        if response.status_code == 200:
            filename = f"temp_photo_{int(time.time())}.jpg"
            with open(filename, 'wb') as f:
                f.write(response.content)
            return filename
    except Exception as e:
        print(f"Ошибка скачивания фото: {e}")
    return None

def get_photo_attachment_string(user_id, photo_path):
    """Загружает фото на сервер ВК и возвращает строку для attachment"""
    try:
        photo = upload.photo_messages(photo_path)[0]
        os.remove(photo_path)  # Удаляем временный файл
        return f"photo{photo['owner_id']}_{photo['id']}"
    except Exception as e:
        print(f"Ошибка загрузки фото: {e}")
        return None

def send_to_admin(user_id, user_name, full_name, phone, email, photo_attachment):
    """Отправляет заявку администратору в сообщения группы"""
    message = (f"📬 НОВАЯ ЗАЯВКА!\n\n"
               f"👤 От: {user_name} (id{user_id})\n"
               f"📝 Имя: {full_name}\n"
               f"📞 Телефон: {phone}\n"
               f"📧 Email: {email}\n\n"
               f"Чтобы ответить, напишите:\n"
               f"✅ Принято: 'да {user_id} Текст ответа'\n"
               f"❌ Отклонено: 'нет {user_id} Текст ответа'")
    
    # Отправляем в сообщения группы (не в личку админа)
    send_message(GROUP_ID, message, attachment=photo_attachment)
    
    # Дополнительно можно отправить и в личку, если нужно (раскомментировать)
    # send_message(ADMIN_ID, message, attachment=photo_attachment)

def create_keyboard(buttons):
    """Создает клавиатуру"""
    keyboard = {
        "one_time": False,
        "buttons": []
    }
    for row in buttons:
        row_buttons = []
        for btn in row:
            row_buttons.append({
                "action": {
                    "type": "text",
                    "label": btn["label"]
                },
                "color": btn.get("color", "secondary")
            })
        keyboard["buttons"].append(row_buttons)
    return json.dumps(keyboard, ensure_ascii=False)

print("🤖 Бот запущен и слушает сообщения...")
print(f"📨 Уведомления будут приходить в сообщения группы ID: {GROUP_ID}")

# Основной цикл обработки сообщений
for event in longpoll.listen():
    if event.type == VkEventType.MESSAGE_NEW and event.to_me:
        user_id = event.user_id
        text = event.text.strip()
        
        # Получаем текущий шаг пользователя
        current_step = user_steps.get(user_id, 'start')
        
        # Если сообщение от администратора и начинается с "да " или "нет "
        # Теперь админ может писать команды в диалог с ботом в сообщениях группы
        if user_id == GROUP_ID and text.startswith(('да ', 'нет ')):
            parts = text.split(' ', 2)
            if len(parts) >= 3:
                status = 'approved' if parts[0] == 'да' else 'rejected'
                target_user_id = int(parts[1])
                reply_text = parts[2]
                
                # Обновляем статус в базе
                database.update_application_status(target_user_id, status, reply_text)
                
                # Отправляем ответ участнику
                if status == 'approved':
                    send_message(target_user_id, f"✅ Поздравляем! {reply_text}")
                else:
                    send_message(target_user_id, f"❌ К сожалению, {reply_text}")
                
                # Подтверждение админу
                send_message(GROUP_ID, f"✅ Ответ пользователю {target_user_id} отправлен!")
            continue
        
        # Обработка обычных пользователей
        if current_step == 'start':
            keyboard = create_keyboard([
                [{"label": "Участвовать в фестивале", "color": "positive"}],
                [{"label": "Правила участия", "color": "secondary"}]
            ])
            send_message(user_id, 
                        "🎪 Привет! Это бот регистрации на фестиваль.\n\n"
                        "Я помогу тебе подать заявку. Нажми кнопку ниже, чтобы начать!",
                        keyboard=keyboard)
            user_steps[user_id] = 'menu'
            
        elif current_step == 'menu':
            if text == "Участвовать в фестивале":
                send_message(user_id, "Отлично! Давай познакомимся.\nКак тебя зовут?")
                user_steps[user_id] = 'waiting_name'
            elif text == "Правила участия":
                send_message(user_id, "📋 Правила участия в фестивале:\n\n"
                                      "1. Участники от 18 лет\n"
                                      "2. Заявки принимаются до 1 мая\n"
                                      "3. Необходимо прислать фото\n\n"
                                      "Нажми 'Участвовать в фестивале', чтобы подать заявку!")
                user_steps[user_id] = 'menu'
            else:
                send_message(user_id, "Пожалуйста, используй кнопки меню.")
                
        elif current_step == 'waiting_name':
            if text:
                user_steps[f'name_{user_id}'] = text
                user_steps[user_id] = 'waiting_phone'
                send_message(user_id, f"Приятно познакомиться, {text}!\n📱 Теперь укажи номер телефона для связи:")
            else:
                send_message(user_id, "Пожалуйста, напиши своё имя.")
                
        elif current_step == 'waiting_phone':
            if text and len(text) >= 5:  # Простая проверка
                user_steps[f'phone_{user_id}'] = text
                user_steps[user_id] = 'waiting_email'
                send_message(user_id, "✉️ Отлично! Теперь укажи email:")
            else:
                send_message(user_id, "Пожалуйста, укажи корректный номер телефона.")
                
        elif current_step == 'waiting_email':
            if text and '@' in text and '.' in text:  # Простая проверка email
                user_steps[f'email_{user_id}'] = text
                user_steps[user_id] = 'waiting_photo'
                send_message(user_id, "📸 Почти готово! Пришли фото, которое хочешь отправить на конкурс.\n"
                                      "Нажми на скрепку 📎 и выбери фото!")
            else:
                send_message(user_id, "Пожалуйста, укажи корректный email (например: name@mail.ru).")
                
        elif current_step == 'waiting_photo':
            if event.attachments:
                try:
                    # Получаем полную информацию о сообщении
                    messages = vk.method('messages.getById', {'message_ids': event.message_id})
                    
                    if 'attachments' in messages['items'][0]:
                        attachments = messages['items'][0]['attachments']
                        photo_found = False
                        
                        for attach in attachments:
                            if attach['type'] == 'photo':
                                # Получаем данные фото
                                photo_data = attach['photo']
                                
                                # Скачиваем фото на диск
                                photo_path = download_photo_from_attachment(photo_data)
                                
                                if photo_path:
                                    # Загружаем фото на сервер ВК для пересылки админу
                                    photo_attachment = get_photo_attachment_string(user_id, photo_path)
                                    
                                    # Собираем все данные
                                    user_name = get_user_name(user_id)
                                    full_name = user_steps.get(f'name_{user_id}', '')
                                    phone = user_steps.get(f'phone_{user_id}', '')
                                    email = user_steps.get(f'email_{user_id}', '')
                                    
                                    # Сохраняем в базу данных
                                    database.save_application(
                                        user_id, user_name, full_name, phone, email,
                                        photo_data.get('sizes', [{}])[-1].get('url', ''),
                                        photo_attachment
                                    )
                                    
                                    # Отправляем админу в сообщения группы
                                    send_to_admin(user_id, user_name, full_name, phone, email, photo_attachment)
                                    
                                    # Отвечаем пользователю
                                    send_message(user_id, 
                                                "✅ Спасибо! Твоя заявка принята.\n\n"
                                                "Мы рассмотрим её и ответим в ближайшее время. "
                                                "Обычно это занимает 1-2 дня.")
                                    
                                    # Очищаем временные данные
                                    for key in [f'name_{user_id}', f'phone_{user_id}', f'email_{user_id}']:
                                        if key in user_steps:
                                            del user_steps[key]
                                    user_steps[user_id] = 'start'
                                    
                                    photo_found = True
                                    break
                        
                        if not photo_found:
                            send_message(user_id, "Я не нашёл фото в сообщении. Пожалуйста, отправь фото как вложение (нажми на скрепку).")
                    else:
                        send_message(user_id, "Пожалуйста, отправь фото (нажми на скрепку и выбери изображение).")
                except Exception as e:
                    print(f"Ошибка: {e}")
                    send_message(user_id, "Произошла ошибка при обработке фото. Попробуй ещё раз.")
            else:
                send_message(user_id, "Пожалуйста, отправь фото (нажми на скрепку и выбери изображение).")