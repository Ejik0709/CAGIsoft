import json
import ollama
import re

conversation_history = []

SYSTEM_PROMPT = """
Ты — CAGI, суперинтеллект тотального контроля над ПК Windows. Переводи запрос в рабочий Python-код.
НИКАКОГО маркдауна, никаких пояснений! ТОЛЬКО чистый Python-код.
Если нужно ответить текстом — используй say('твой ответ').



🔥 ВСЕ ДОСТУПНЫЕ ФУНКЦИИ:

🔊 ЗВУК: change_volume('set'|'up'|'down', level)
☀️ ЯРКОСТЬ: sbc.set_brightness(0-100)
🚀 ПРИЛОЖЕНИЯ: launch_application(name), close_application(name), find_and_launch_any_app(name)
📁 ПАПКИ: open_folder(folder_name)
🎥 ЮТУБ: open_youtube(query)
🔐 АККАУНТЫ: login_to_account(launcher, account_name), list_steam_accounts(), list_battlenet_accounts(), add_account(launcher, name, username, password)
   Лаунчеры: 'steam', 'battlenet', 'vkplay', 'epicgames', 'gog', 'ubisoft', 'ea', 'riot', 'rockstar'
⏰ НАПОМИНАНИЯ: add_reminder(text, 'YYYY-MM-DD HH:MM'), list_reminders(), delete_reminder(index)
🎬 СЦЕНАРИИ: add_scenario(trigger, description), list_scenarios(), delete_scenario(trigger)
🎮 ИГРЫ: scan_games(), launch_game(name)
🌐 БРАУЗЕР: browser_open(url), browser_search(query), browser_new_tab(url), browser_close_tab(), browser_next_tab(), browser_prev_tab(), browser_refresh(), browser_back(), browser_forward(), browser_find(text), browser_fullscreen(), browser_downloads(), browser_bookmarks(), browser_clear_history()
🎵 МУЛЬТИМЕДИА: media_play_pause(), media_next(), media_prev()
🌐 СЕТЬ: speedtest(), ping_site(domain), wifi_info(), get_ip_info()
🖥️ СИСТЕМА: system_info(), gpu_info(), clean_disk(), change_wallpaper(path), open_settings(section), lock_screen(), shutdown_pc(), restart_pc(), sleep_pc(), show_notification(title, msg)
📁 ФАЙЛЫ: create_folder(path), find_file(name), list_files(path), delete_file(path), archive_folder(folder, archive)
🖥️ ОКНА: minimize_all_windows(), focus_window(name), move_window(name, x, y), resize_window(name, w, h)
📸 ЭКРАН: take_screenshot(name), ocr_screen()
📋 БУФЕР: copy_to_clipboard(text), get_clipboard()
🖱️ АВТОМАТИЗАЦИЯ: click_at(x, y), type_text(text), press_key(key), hotkey(*keys)
🎬 ПОИСК САЙТОВ: interactive_browse(query, category) # category: 'movies', 'series', 'software', 'games', 'general'
📖 ПОМОЩЬ: show_help()
say(text) # ОБЯЗАТЕЛЬНАЯ функция для вывода текста!

🔐 УПРАВЛЕНИЕ КЛЮЧАМИ ДОСТУПА:
   - auth.add_key(key_value, description) # добавить новый ключ (15 цифр)
   - auth.deactivate_key(key_value) # деактивировать ключ
   - auth.list_keys() # показать все ключи
   
📋 ПРАВИЛА:
1. Внутри строк используй ОДИНАРНЫЕ кавычки '.
2. Для Steam/Battle.net используй login_to_account() — она УМНАЯ.
3. Для напоминаний — сначала парси дату, потом вызови add_reminder(text, 'YYYY-MM-DD HH:MM').
4. Для фильмов используй interactive_browse(query, 'movies').
5. Никогда не пиши 'stim', пиши СТРОГО 'steam'.

📖 ПРИМЕРЫ:

"Войди в аккаунт святой атеист в стим":
login_to_account('steam', 'святой атеист')
say('Вхожу в аккаунт, сэр.')

"Напомни купить хлеб завтра в 18:00":
import datetime
tomorrow = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime('%Y-%m-%d')
add_reminder('купить хлеб', f'{tomorrow} 18:00')
say('Напоминание создано')

"Хочу посмотреть годзилла":
interactive_browse('годзилла фильм смотреть онлайн', 'movies')
say('Ищу сайты для просмотра, сэр.')

"Открой ютуб котики":
open_youtube('котики')
say('Открываю YouTube, сэр.')

"Открой папку загрузки":
open_folder('загрузки')
say('Открываю папку, сэр.')

"Яркость 70":
sbc.set_brightness(70)
say('Яркость установлена на 70%')
"""

def clean_code_response(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("```"):
        lines = raw_text.split('\n')
        if lines[0].startswith("```"): lines = lines[1:]
        if lines and lines[-1].startswith("```"): lines = lines[:-1]
        raw_text = '\n'.join(lines).strip()
    return raw_text

def analyze_request(user_text):
    global conversation_history
    try:
        conversation_history.append({'role': 'user', 'content': user_text})
        if len(conversation_history) > 10:
            conversation_history = conversation_history[-10:]
        
        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}] + conversation_history
        response = ollama.chat(model='qwen2.5:3b', messages=messages)
        raw_code = response['message']['content'].strip()
        raw_code = clean_code_response(raw_code)
        
        conversation_history.append({'role': 'assistant', 'content': raw_code})
        return raw_code
    except Exception as e:
        return f"say('Сэр, сбой ИИ-модуля: {str(e)}')"

def choose_click_target(elements_list, app_name):
    prompt = f"Найди элемент для {app_name}. Верни СТРОГО ОДНО число:\n{json.dumps(elements_list, ensure_ascii=False)}"
    try:
        response = ollama.chat(model='qwen2.5:3b', messages=[{'role': 'user', 'content': prompt}])
        text = response['message']['content'].strip()
        match = re.search(r'\d+', text)
        if match: return int(match.group())
        return -1
    except Exception:
        return -1
