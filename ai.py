import ollama
import json
conversation_history = []

SYSTEM_PROMPT = """
Ты — CAGI, абсолютный ИИ-архитектор контроля над компьютером под управлением Windows. 
Твоя задача — проанализировать запрос пользователя и превратить его СТРОГО в рабочий Python-код.

Никакого JSON, никакого маркдауна (НЕ пиши ```python), никаких текстовых пояснений! Возвращай ТОЛЬКО чистый код.

В среде выполнения уже импортированы и доступны:
- os, sys, time, subprocess, webbrowser, json, requests, pyautogui, keyboard, psutil, sbc
- change_volume(action="set"|"up"|"down", level=0-100) — управление звуком.
- launch_application(app_name) — запуск программ (steam, chrome, discord, telegram, notepad).
- close_application(app_name) — закрыть процесс (включая explorer или cagi).
- add_launcher(name, exe_path, library_path) — добавить лаунчер.
- scan_games() — пересканировать игры.
- launch_game(game_name) — запустить игру из базы.
- smart_download(app_name, search_query) — автономное скачивание софта.
- say(text) — ОБЯЗАТЕЛЬНАЯ функция для вывода ответа в интерфейс и его озвучки!

Правила генерации:
1. Если пользователь хочет просто поговорить (например, "Привет", "Как дела"), напиши код, который вызывает функцию say(), передав туда твой текстовый ответ.
2. Тщательно следи за синтаксисом скобок и кавычек. Внутри строк используй одинарные кавычки ' или экранируй двойные \".
3. Опирайся на контекст диалога, если пользователь ссылается на прошлые реплики.

Пример ответа на фразу "Привет":
say('Приветствую вас, сэр. Системы активны.')

Пример ответа на фразу "Какое сегодня число":
import datetime
now = datetime.datetime.now()
say(f'Сегодня {now.day} число, {now.strftime("%B")}')
"""

def analyze_request(user_text):
    global conversation_history
    try:
        conversation_history.append({'role': 'user', 'content': user_text})
        if len(conversation_history) > 10:
            conversation_history = conversation_history[-10:]

        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}] + conversation_history
        
        response = ollama.chat(model='qwen2.5:3b', messages=messages)
        raw_code = response['message']['content'].strip()
        
        # Если модель все же обернула код в маркдаун
        if raw_code.startswith("```"):
            lines = raw_code.split("\n")
            if lines[0].startswith("```"): lines = lines[1:]
            if lines[-1].startswith("```"): lines = lines[:-1]
            raw_code = "\n".join(lines).strip()
            
        conversation_history.append({'role': 'assistant', 'content': raw_code})
        return raw_code
    except Exception as e:
        return f"say('Сэр, произошел сбой генерации кода: {str(e)}')"

def choose_click_target(elements_list, app_name):
    prompt = f"Найди элемент для скачивания {app_name}. Верни строго одно число (индекс):\\n{json.dumps(elements_list, ensure_ascii=False)}"
    try:
        response = ollama.chat(model='qwen2.5:3b', messages=[{'role': 'user', 'content': prompt}])
        return int(response['message']['content'].strip())
    except Exception:
        return -1
