import os
import sys
import subprocess
import time
import webbrowser
import json
import queue
import threading
import re
import base64
import datetime
import pyautogui
import keyboard
import requests
import psutil
import screen_brightness_control as sbc
import speech_recognition as sr
import ctypes
import pygetwindow as gw
import pyperclip
import auth
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                              QHBoxLayout, QTextEdit, QLineEdit, QPushButton, 
                              QLabel, QDialog, QListWidget, QListWidgetItem,
                              QCalendarWidget)
from PyQt6.QtCore import pyqtSignal, QObject, QDate, Qt
from PyQt6.QtGui import QTextCharFormat, QColor, QBrush
import ai
import style
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()  # Fallback для старых Windows
    except Exception:
        pass

# ✅ ГЛОБАЛЬНЫЙ ОБРАБОТЧИК
def global_exception_handler(exc_type, exc_value, exc_traceback):
    import traceback
    error_msg = ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    print(f"\n[CAGI ERROR]: {error_msg}\n")

sys.excepthook = global_exception_handler
threading.excepthook = lambda args: global_exception_handler(args.exc_type, args.exc_value, args.exc_traceback)

# ... остальной код brain.py без изменений ...
# --- 🛡️ АДМИН ПРАВА ---
def is_admin():
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception: return False

ADMIN_STATUS = is_admin()
if not ADMIN_STATUS:
    try:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    except Exception: pass
    sys.exit(0)

# --- 📂 БАЗЫ ДАННЫХ ---
DB_PATH = "games_base.json"
ACCOUNTS_DB_PATH = "accounts_db.json"
MEMORY_PATH = "memory.json"

if not os.path.exists(DB_PATH):
    default_db = {
        "launchers": {
            "steam": {"exe": "steam://", "lib": r"C:\Program Files (x86)\Steam\steamapps\common"},
            "epicgames": {"exe": "com.epicgames.launcher://", "lib": r"C:\Program Files\Epic Games"}
        },
        "installed_games": {}
    }
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(default_db, f, indent=4, ensure_ascii=False)

if not os.path.exists(ACCOUNTS_DB_PATH):
    default_accounts = {"steam": {}, "battlenet": {}, "vkplay": {}, "epicgames": {},
                        "gog": {}, "ubisoft": {}, "ea": {}, "riot": {}, "rockstar": {}}
    with open(ACCOUNTS_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(default_accounts, f, indent=4, ensure_ascii=False)

def load_memory():
    if not os.path.exists(MEMORY_PATH):
        default = {"admin_status": ADMIN_STATUS, "reminders": [], "scenarios": {}, "next_reminder_id": 1}
        with open(MEMORY_PATH, "w", encoding="utf-8") as f:
            json.dump(default, f, indent=4, ensure_ascii=False)
        return default
    with open(MEMORY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_memory(data):
    data["admin_status"] = ADMIN_STATUS
    with open(MEMORY_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_db():
    with open(DB_PATH, "r", encoding="utf-8") as f: return json.load(f)
def save_db(data):
    with open(DB_PATH, "w", encoding="utf-8") as f: json.dump(data, f, indent=4, ensure_ascii=False)
def load_accounts():
    with open(ACCOUNTS_DB_PATH, "r", encoding="utf-8") as f: return json.load(f)
def save_accounts(data):
    with open(ACCOUNTS_DB_PATH, "w", encoding="utf-8") as f: json.dump(data, f, indent=4, ensure_ascii=False)

def encrypt_password(password):
    return base64.b64encode(password.encode()).decode()
def decrypt_password(encrypted):
    return base64.b64decode(encrypted.encode()).decode()

# --- 🔥 БАЗОВЫЕ ФУНКЦИИ ---
def start_ollama_if_needed():
    try:
        output = subprocess.check_output('tasklist /FI "IMAGENAME eq ollama.exe"', shell=True).decode('cp866', errors='ignore')
        if "ollama.exe" in output: return
    except Exception: pass
    try:
        subprocess.Popen(["ollama", "serve"], creationflags=0x08000000)
        time.sleep(2)
    except Exception: pass

def change_volume(action, level=None):
    try:
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume.iid, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        current = volume.GetMasterVolumeLevelScalar()
        if action == "set" and level is not None:
            volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level / 100.0)), None)
        elif action == "up":
            volume.SetMasterVolumeLevelScalar(min(1.0, current + 0.1), None)
        elif action == "down":
            volume.SetMasterVolumeLevelScalar(max(0.0, current - 0.1), None)
    except Exception: pass

def launch_application(app_name, extra_args=None):
    app_name = app_name.lower().strip()
    aliases = {
        "stim": "steam", "стим": "steam",
        "хром": "chrome", "hrom": "chrome", "браузер": "chrome", "гугл": "chrome",
        "дискорд": "discord", "диск": "discord",
        "телега": "telegram", "телеграм": "telegram",
        "блокнот": "notepad", "проводник": "explorer", "папки": "explorer",
        "battlenet": "battlenet", "battle.net": "battlenet", "баттлнет": "battlenet",
        "vkplay": "vkplay", "вк плей": "vkplay",
        "epicgames": "epicgames", "epic": "epicgames", "эпик": "epicgames",
        "gog": "gog", "gog galaxy": "gog",
        "ubisoft": "ubisoft", "юбисофт": "ubisoft", "uplay": "ubisoft",
        "ea": "ea", "origin": "ea",
        "riot": "riot", "риот": "riot",
        "rockstar": "rockstar", "рокстар": "rockstar",
        "spotify": "spotify", "спотифай": "spotify",
        "obs": "obs", "obs studio": "obs"
    }
    if app_name in aliases: app_name = aliases[app_name]
    
    if app_name == "steam" and extra_args:
        steam_path = r"C:\Program Files (x86)\Steam\steam.exe"
        if os.path.exists(steam_path):
            subprocess.Popen([steam_path] + extra_args)
            return
    
    uri_shortcuts = {
        "steam": "steam://open/main", "discord": "discord://", "telegram": "tg://",
        "epicgames": "com.epicgames.launcher://", "battlenet": "battlenet://"
    }
    if app_name in uri_shortcuts:
        os.system(f'start {uri_shortcuts[app_name]}')
        return

    paths = {
        "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe"],
        "discord": [os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")],
        "steam": [r"C:\Program Files (x86)\Steam\steam.exe"],
        "notepad": ["notepad.exe"],
        "explorer": ["explorer.exe"],
        "battlenet": [r"C:\Program Files (x86)\Battle.net\Battle.net.exe"],
        "vkplay": [os.path.expandvars(r"%LOCALAPPDATA%\VKPlay\VKPlay.exe")],
        "epicgames": [r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win32\EpicGamesLauncher.exe"],
        "gog": [r"C:\Program Files (x86)\GOG Galaxy\GalaxyClient.exe"],
        "ubisoft": [r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\UbisoftConnect.exe"],
        "spotify": [os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")],
    }
    
    if app_name in paths:
        for path in paths[app_name]:
            if "Update.exe" in path and app_name == "discord":
                subprocess.Popen([path, "--processStart", "Discord.exe"])
                return
            if os.path.exists(path) or path in ["notepad.exe", "explorer.exe"]:
                subprocess.Popen([path])
                return
    os.system(f'start {app_name}')

def close_application(app_name):
    app_name = app_name.lower().strip()
    aliases = {"стим": "steam", "хром": "chrome", "дискорд": "discord", "ядро": "cagi"}
    if app_name in aliases: app_name = aliases[app_name]
    
    process_map = {
        "chrome": "chrome.exe", "steam": "steam.exe", "discord": "Discord.exe",
        "telegram": "telegram.exe", "cagi": "python.exe"
    }
    target = process_map.get(app_name, app_name)
    
    if app_name == "cagi":
        style.speak("Отключаю системы, сэр.")
        time.sleep(1)
        QApplication.quit()
        sys.exit(0)
        
    for proc in psutil.process_iter(['name']):
        try:
            if proc.info['name'] and proc.info['name'].lower() == target.lower():
                proc.kill()
        except Exception: continue

# --- 📁 ПАПКИ ---
def open_folder(folder_name):
    folder_name = folder_name.lower().strip()
    aliases = {
        "загрузки": os.path.expandvars(r"%USERPROFILE%\Downloads"),
        "документы": os.path.expandvars(r"%USERPROFILE%\Documents"),
        "рабочий стол": os.path.expandvars(r"%USERPROFILE%\Desktop"),
        "изображения": os.path.expandvars(r"%USERPROFILE%\Pictures"),
        "видео": os.path.expandvars(r"%USERPROFILE%\Videos"),
        "музыка": os.path.expandvars(r"%USERPROFILE%\Music"),
        "проводник": "explorer.exe"
    }
    path = aliases.get(folder_name, folder_name)
    if os.path.exists(path):
        os.startfile(path)
        style.speak(f"Открываю {folder_name}")
    elif path == "explorer.exe":
        subprocess.Popen(["explorer.exe"])
        style.speak("Открываю проводник")
    else:
        style.speak(f"Папка {folder_name} не найдена")

# --- 🎥 ЮТУБ ---
def open_youtube(query):
    url = f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
    webbrowser.open(url)
    style.speak(f"Открываю YouTube: {query}")

# --- 🔐 STEAM ПАРСЕР ---
def parse_steam_vdf():
    vdf_path = r"C:\Program Files (x86)\Steam\config\loginusers.vdf"
    if not os.path.exists(vdf_path): return []
    try:
        with open(vdf_path, 'r', encoding='utf-8') as f:
            content = f.read()
        accounts = []
        current_steam_id = None
        current_account = {}
        for line in content.split('\n'):
            line = line.strip()
            if not line: continue
            if line.startswith('"7656') and line.endswith('"'):
                current_steam_id = line.strip('"')
                current_account = {'steam_id': current_steam_id}
                continue
            if current_steam_id and line.startswith('"'):
                parts = line.split('"')
                if len(parts) >= 4:
                    current_account[parts[1]] = parts[3]
            if line == '}' and current_steam_id and current_account:
                if 'AccountName' in current_account:
                    accounts.append(current_account)
                current_steam_id = None
                current_account = {}
        return accounts
    except Exception: return []

def list_steam_accounts():
    accounts = parse_steam_vdf()
    if not accounts:
        style.speak("В Steam нет сохранённых аккаунтов")
        return []
    style.speak(f"Найдено {len(accounts)} аккаунтов в Steam:")
    for i, acc in enumerate(accounts, 1):
        name = acc.get('AccountName', 'unknown')
        persona = acc.get('PersonaName', '')
        recent = " (текущий)" if acc.get('MostRecent', '0') == "1" else ""
        display = f"{persona} ({name})" if persona else name
        style.speak(f"{i}. {display}{recent}")
    return accounts

def switch_steam_account(account_name):
    account_name = account_name.lower().strip()
    accounts = parse_steam_vdf()
    if not accounts:
        style.speak("В Steam нет сохранённых аккаунтов")
        return False
    target = None
    for acc in accounts:
        if account_name in acc.get('AccountName', '').lower() or account_name in acc.get('PersonaName', '').lower():
            target = acc
            break
    if not target:
        style.speak(f"Аккаунт {account_name} не найден в Steam")
        return False
    style.speak(f"Переключаюсь на {target.get('AccountName')}")
    try:
        for proc in psutil.process_iter(['name']):
            try:
                if proc.info['name'] and 'steam' in proc.info['name'].lower():
                    proc.kill()
            except Exception: pass
        time.sleep(2)
        steam_path = r"C:\Program Files (x86)\Steam\steam.exe"
        if os.path.exists(steam_path):
            subprocess.Popen([steam_path, "-login", target.get('AccountName')])
            style.speak("Вход выполнен")
            return True
    except Exception as e:
        style.speak(f"Ошибка: {e}")
    return False

# --- 🔐 BATTLE.NET ПАРСЕР ---
def parse_battlenet_accounts():
    config_path = os.path.join(os.path.expandvars(r"%APPDATA%"), "Battle.net", "Battle.net.config")
    if not os.path.exists(config_path): return []
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()
        content_clean = re.sub(r'//.*?\n', '\n', content)
        try:
            data = json.loads(content_clean)
        except Exception:
            data = {}
        found_emails = set()
        def extract_emails(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k.lower() in ['email', 'lastemail', 'accountname'] and isinstance(v, str) and '@' in v:
                        found_emails.add(v)
                    extract_emails(v)
            elif isinstance(obj, list):
                for item in obj: extract_emails(item)
        extract_emails(data)
        found_emails.update(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', content))
        last_email = ""
        try:
            last_email = data.get("Account", {}).get("battle.net", {}).get("LastEmail", "")
        except Exception: pass
        return [{'email': e, 'is_last': e == last_email} for e in found_emails]
    except Exception: return []

def list_battlenet_accounts():
    accounts = parse_battlenet_accounts()
    if not accounts:
        style.speak("В Battle.net нет аккаунтов")
        return []
    style.speak(f"Найдено {len(accounts)} аккаунтов в Battle.net:")
    for i, acc in enumerate(accounts, 1):
        mark = " (текущий)" if acc.get('is_last') else ""
        style.speak(f"{i}. {acc.get('email')}{mark}")
    return accounts

def switch_battlenet_account(email):
    email = email.lower().strip()
    accounts = parse_battlenet_accounts()
    target = None
    for acc in accounts:
        if email in acc.get('email', '').lower():
            target = acc
            break
    if not target:
        style.speak(f"Аккаунт {email} не найден в Battle.net")
        return False
    target_email = target.get('email')
    style.speak(f"Переключаюсь на {target_email}")
    try:
        for proc in psutil.process_iter(['name']):
            try:
                if proc.info['name'] and 'battle' in proc.info['name'].lower():
                    proc.kill()
            except Exception: pass
        time.sleep(2)
        config_path = os.path.join(os.path.expandvars(r"%APPDATA%"), "Battle.net", "Battle.net.config")
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                content = f.read()
            content_clean = re.sub(r'//.*?\n', '\n', content)
            try:
                data = json.loads(content_clean)
                data.setdefault("Account", {}).setdefault("battle.net", {})["LastEmail"] = target_email
                with open(config_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=4, ensure_ascii=False)
            except Exception: pass
        bn_path = r"C:\Program Files (x86)\Battle.net\Battle.net.exe"
        if os.path.exists(bn_path):
            subprocess.Popen([bn_path])
            style.speak(f"Вход в {target_email}")
            return True
    except Exception as e:
        style.speak(f"Ошибка: {e}")
    return False

def login_to_account(launcher_name, account_name):
    launcher_name = launcher_name.lower().strip()
    account_name = account_name.lower().strip()
    
    if launcher_name == "steam":
        style.speak(f"Ищу {account_name} в Steam")
        if switch_steam_account(account_name): return
        accounts = load_accounts()
        if "steam" in accounts and account_name in accounts["steam"]:
            data = accounts["steam"][account_name]
            for proc in psutil.process_iter(['name']):
                try:
                    if proc.info['name'] and 'steam' in proc.info['name'].lower():
                        proc.kill()
                except Exception: pass
            time.sleep(2)
            steam_path = r"C:\Program Files (x86)\Steam\steam.exe"
            if os.path.exists(steam_path):
                subprocess.Popen([steam_path, "-login", data["username"], decrypt_password(data["password"])])
                style.speak("Вход выполнен")
            return
        style.speak(f"Аккаунт {account_name} не найден")
        return
    
    if launcher_name in ["battlenet", "battle.net", "баттлнет"]:
        style.speak(f"Ищу {account_name} в Battle.net")
        if switch_battlenet_account(account_name): return
        style.speak(f"Аккаунт {account_name} не найден")
        return
    
    style.speak(f"Лаунчер {launcher_name} не поддерживается")

# --- 🌐 БРАУЗЕР ---
def browser_open(url):
    if not url.startswith('http'): url = 'https://' + url
    webbrowser.open(url)
    style.speak(f"Открываю {url}")

def browser_search(query):
    url = f"https://www.google.com/search?q={requests.utils.quote(query)}"
    webbrowser.open(url)

def browser_new_tab(url=None):
    pyautogui.hotkey('ctrl', 't')
    time.sleep(0.3)
    if url:
        pyperclip.copy(url)
        pyautogui.hotkey('ctrl', 'v')
        pyautogui.press('enter')

def browser_close_tab(): pyautogui.hotkey('ctrl', 'w')
def browser_next_tab(): pyautogui.hotkey('ctrl', 'tab')
def browser_prev_tab(): pyautogui.hotkey('ctrl', 'shift', 'tab')
def browser_refresh(): pyautogui.hotkey('f5')
def browser_back(): pyautogui.hotkey('alt', 'left')
def browser_forward(): pyautogui.hotkey('alt', 'right')

def browser_find(text):
    pyautogui.hotkey('ctrl', 'f')
    time.sleep(0.3)
    pyperclip.copy(text)
    pyautogui.hotkey('ctrl', 'v')

def browser_fullscreen(): pyautogui.press('f11')
def browser_downloads(): pyautogui.hotkey('ctrl', 'j')
def browser_bookmarks(): pyautogui.hotkey('ctrl', 'shift', 'o')

def browser_clear_history():
    pyautogui.hotkey('ctrl', 'shift', 'del')
    time.sleep(1)
    pyautogui.press('enter')
    style.speak("История очищена")

# --- 🎵 МУЛЬТИМЕДИА ---
def media_play_pause(): pyautogui.press('playpause')
def media_next(): pyautogui.press('nexttrack')
def media_prev(): pyautogui.press('prevtrack')

# --- 🌐 СЕТЬ ---
def speedtest():
    style.speak("Тестирую скорость")
    try:
        import speedtest
        st = speedtest.Speedtest()
        st.get_best_server()
        d = round(st.download() / 1_000_000, 2)
        u = round(st.upload() / 1_000_000, 2)
        style.speak(f"Загрузка {d} Мбит, отдача {u} Мбит")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def ping_site(domain):
    try:
        result = subprocess.run(['ping', '-n', '4', domain], capture_output=True, text=True, encoding='cp866')
        style.speak(f"Пинг {domain}: {result.stdout[-200:]}")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def wifi_info():
    try:
        result = subprocess.run(['netsh', 'wlan', 'show', 'interfaces'], capture_output=True, text=True, encoding='cp866')
        style.speak(f"Wi-Fi: {result.stdout[:500]}")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def get_ip_info():
    try:
        r = requests.get('https://ipapi.co/json/', timeout=5)
        d = r.json()
        style.speak(f"IP: {d.get('ip')}, Город: {d.get('city')}, Провайдер: {d.get('org')}")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

# --- 🖥️ СИСТЕМА ---
def open_settings(section):
    sections = {
        'display': 'ms-settings:display', 'network': 'ms-settings:network',
        'bluetooth': 'ms-settings:bluetooth', 'privacy': 'ms-settings:privacy',
        'windowsupdate': 'ms-settings:windowsupdate', 'sound': 'ms-settings:sound',
        'power': 'ms-settings:powersleep'
    }
    if section in sections:
        os.system(f'start {sections[section]}')
    else:
        os.system('start ms-settings:')
    style.speak("Открываю настройки")

def lock_screen():
    os.system('rundll32.exe user32.dll,LockWorkStation')
    style.speak("Экран заблокирован")

def shutdown_pc():
    style.speak("Выключаю компьютер")
    time.sleep(1)
    os.system('shutdown /s /t 0')

def restart_pc():
    style.speak("Перезагружаю")
    time.sleep(1)
    os.system('shutdown /r /t 0')

def sleep_pc():
    style.speak("Спящий режим")
    time.sleep(1)
    os.system('rundll32.exe powrprof.dll,SetSuspendState 0,1,0')

def change_wallpaper(path):
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "Wallpaper", 0, winreg.REG_SZ, path)
        winreg.CloseKey(key)
        ctypes.windll.user32.SystemParametersInfoW(20, 0, path, 3)
        style.speak("Обои изменены")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def gpu_info():
    try:
        result = subprocess.run(['wmic', 'path', 'win32_VideoController', 'get', 'name'], 
                               capture_output=True, text=True, encoding='cp866')
        style.speak(f"Видеокарта: {result.stdout.strip().split(chr(10))[-1]}")
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def clean_disk():
    style.speak("Запускаю очистку диска")
    os.system('cleanmgr /d C')

def show_notification(title, message):
    try:
        from winotify import Notification
        toast = Notification(app_id="CAGI", title=title, msg=message)
        toast.show()
    except Exception as e:
        style.speak(f"Не удалось показать уведомление: {e}")

# --- 📁 ФАЙЛЫ ---
def create_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        style.speak(f'Папка {path} создана')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def find_file(filename, search_path='C:\\Users'):
    try:
        for root, dirs, files in os.walk(search_path):
            if filename in files:
                full_path = os.path.join(root, filename)
                style.speak(f'Файл найден: {full_path}')
                return full_path
        style.speak(f'Файл {filename} не найден')
        return None
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def list_files(path='C:\\Users', limit=20):
    try:
        items = os.listdir(path)[:limit]
        style.speak(f"В папке {path}: {', '.join(items[:10])}")
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def delete_file(path):
    try:
        if os.path.exists(path):
            os.remove(path)
            style.speak(f'Файл удалён')
        else:
            style.speak('Файл не найден')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def archive_folder(folder_path, archive_name):
    try:
        import shutil
        shutil.make_archive(archive_name, 'zip', folder_path)
        style.speak(f'Архив {archive_name}.zip создан')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

# --- 🖥️ ОКНА ---
def minimize_all_windows():
    pyautogui.hotkey('win', 'd')
    style.speak('Сворачиваю все окна')

def focus_window(app_name):
    try:
        windows = gw.getWindowsWithTitle(app_name)
        if windows:
            windows[0].activate()
            style.speak(f'Переключаюсь на {app_name}')
        else:
            style.speak(f'Окно не найдено')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def move_window(app_name, x, y):
    try:
        windows = gw.getWindowsWithTitle(app_name)
        if windows:
            windows[0].moveTo(x, y)
            style.speak(f'Окно перемещено')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def resize_window(app_name, w, h):
    try:
        windows = gw.getWindowsWithTitle(app_name)
        if windows:
            windows[0].resizeTo(w, h)
            style.speak(f'Размер изменён')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

# --- 📸 ЭКРАН ---
def take_screenshot(name='screenshot'):
    try:
        path = f'{name}_{int(time.time())}.png'
        pyautogui.screenshot(path)
        style.speak(f'Скриншот: {path}')
        return path
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def ocr_screen():
    try:
        import easyocr
        from PIL import Image
        path = take_screenshot('ocr_temp')
        if path:
            reader = easyocr.Reader(['ru', 'en'])
            result = reader.readtext(Image.open(path))
            text = ' '.join([r[1] for r in result])
            style.speak(f"Текст: {text[:300]}")
            os.remove(path)
    except Exception as e:
        style.speak(f'Ошибка OCR: {e}')

# --- 📋 БУФЕР ---
def copy_to_clipboard(text):
    try:
        pyperclip.copy(text)
        style.speak('Скопировал')
    except Exception as e:
        style.speak(f'Ошибка: {e}')

def get_clipboard():
    try:
        text = pyperclip.paste()
        style.speak(f'В буфере: {text[:200]}')
        return text
    except Exception as e:
        style.speak(f'Ошибка: {e}')

# --- 🖱️ АВТОМАТИЗАЦИЯ ---
def click_at(x, y): pyautogui.click(x, y)
def type_text(text):
    try:
        pyperclip.copy(text)
        time.sleep(0.1)
        pyautogui.hotkey('ctrl', 'v')
    except Exception: pass
def press_key(key): pyautogui.press(key)
def hotkey(*keys): pyautogui.hotkey(*keys)

# --- 🔍 УМНЫЙ ПОИСК ---
def find_and_launch_any_app(app_name):
    style.speak(f"Ищу {app_name}")
    search_paths = [
        r"C:\Program Files", r"C:\Program Files (x86)",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs"),
        os.path.expandvars(r"%USERPROFILE%\Desktop")
    ]
    found_apps = []
    app_name_lower = app_name.lower()
    for search_path in search_paths:
        if not os.path.exists(search_path): continue
        try:
            for root, dirs, files in os.walk(search_path):
                for file in files:
                    if file.lower().endswith('.exe') and app_name_lower in file.lower():
                        full_path = os.path.join(root, file)
                        from difflib import SequenceMatcher
                        sim = SequenceMatcher(None, app_name_lower, file.lower()).ratio()
                        found_apps.append({'name': file, 'path': full_path, 'sim': sim})
                if len(found_apps) > 20: break
        except Exception: continue
    
    if not found_apps:
        style.speak(f"{app_name} не найдено")
        return None
    
    found_apps.sort(key=lambda x: x['sim'], reverse=True)
    best = found_apps[0]
    style.speak(f"Найдено: {best['name']}")
    try:
        subprocess.Popen([best['path']])
        return best['path']
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def interactive_browse(query, category='general'):
    style.speak(f"Ищу: {query}")
    try:
        from playwright.sync_api import sync_playwright
        queries = {
            'movies': f'{query} смотреть онлайн',
            'series': f'{query} сериал смотреть',
            'software': f'{query} скачать',
            'general': query
        }
        search_term = queries.get(category, query)
        
        cagi_profile = os.path.join(os.path.expandvars(r"%LOCALAPPDATA%"), "CAGI_Chrome_Profile")
        
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=cagi_profile, channel="chrome", headless=False,
                args=['--disable-blink-features=AutomationControlled', '--no-first-run', '--start-maximized'],
                ignore_default_args=['--enable-automation']
            )
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            """)
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(f"https://www.google.com/search?q={search_term}")
            page.wait_for_timeout(3000)
            
            results = page.locator("div.g").all()
            sites_list = []
            for idx, result in enumerate(results[:15]):
                try:
                    title = result.locator("h3").first.inner_text().strip()
                    url = result.locator("a").first.get_attribute("href")
                    if title and url and url.startswith('http'):
                        sites_list.append({'index': idx, 'title': title, 'url': url})
                except Exception: continue
            
            if not sites_list:
                context.close()
                style.speak("Ничего не найдено")
                return None
            
            context.close()
            selected_index = _show_website_selection_dialog(sites_list, query)
            if selected_index is not None and selected_index < len(sites_list):
                site = sites_list[selected_index]
                style.speak(f"Открываю: {site['title']}")
                webbrowser.open(site['url'])
                return site['url']
            return None
    except Exception as e:
        style.speak(f"Ошибка: {e}")

def _show_website_selection_dialog(sites_list, query):
    if not QApplication.instance(): return 0
    dialog = QDialog()
    dialog.setWindowTitle(f"Выберите сайт: {query}")
    dialog.resize(700, 500)
    dialog.setStyleSheet("""
        QDialog { background-color: #0B0F19; }
        QListWidget { background-color: #111827; color: #00FFCC; font-family: 'Consolas'; border: 1px solid #1F2937; border-radius: 8px; }
        QListWidget::item { padding: 10px; border-bottom: 1px solid #1F2937; }
        QListWidget::item:selected { background-color: #00FFCC; color: #0B0F19; }
        QPushButton { background-color: #00FFCC; color: #0B0F19; font-weight: bold; border-radius: 6px; padding: 10px 20px; }
    """)
    layout = QVBoxLayout()
    label = QLabel(f"Найдено {len(sites_list)} сайтов:")
    label.setStyleSheet("color: #9CA3AF; font-size: 14px; font-weight: bold;")
    layout.addWidget(label)
    list_widget = QListWidget()
    for site in sites_list:
        list_widget.addItem(QListWidgetItem(f"{site['title']}\n{site['url']}"))
    layout.addWidget(list_widget)
    button_layout = QHBoxLayout()
    select_btn = QPushButton("ОТКРЫТЬ")
    cancel_btn = QPushButton("ОТМЕНА")
    selected_index = [None]
    def on_select():
        current_row = list_widget.currentRow()
        if current_row >= 0:
            selected_index[0] = current_row
            dialog.accept()
    select_btn.clicked.connect(on_select)
    cancel_btn.clicked.connect(dialog.reject)
    button_layout.addWidget(select_btn)
    button_layout.addWidget(cancel_btn)
    layout.addLayout(button_layout)
    dialog.setLayout(layout)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return selected_index[0]
    return None

# --- 🎮 ИГРЫ ---
def scan_games():
    db = load_db()
    db["installed_games"] = {}
    for launcher, paths in db["launchers"].items():
        lib_path = paths.get("lib", "")
        if os.path.exists(lib_path):
            for item in os.listdir(lib_path):
                full_item_path = os.path.join(lib_path, item)
                if os.path.isdir(full_item_path):
                    for root, dirs, files in os.walk(full_item_path):
                        exe_files = [f for f in files if f.endswith(".exe") and "crash" not in f.lower()]
                        if exe_files:
                            db["installed_games"][item.lower()] = {
                                "name": item, "exe": os.path.join(root, exe_files[0]), "launcher": launcher
                            }
                            break
    save_db(db)
    return f"Найдено игр: {len(db['installed_games'])}"

def launch_game(game_name):
    db = load_db()
    game_key = game_name.lower()
    if game_key in db["installed_games"]:
        os.startfile(db["installed_games"][game_key]["exe"])
        return f"Запускаю {db['installed_games'][game_key]['name']}"
    return f"Игра не найдена"

# --- ⏰ НАПОМИНАНИЯ ---
def add_reminder(text, datetime_str):
    """✅ ИСПРАВЛЕНО: озвучка через сигнал GUI — НЕ блокирует поток ИИ"""
    try:
        target_dt = datetime.datetime.strptime(datetime_str, '%Y-%m-%d %H:%M')
        memory = load_memory()
        reminder_id = memory.get("next_reminder_id", 1)
        memory["reminders"].append({
            "id": reminder_id, "text": text, "datetime": datetime_str,
            "done": False, "created": datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
        })
        memory["next_reminder_id"] = reminder_id + 1
        save_memory(memory)
        
        # ✅ Озвучка через сигнал GUI (НЕ блокирует!)
        speak_msg = f"Напоминание создано: {text}, {target_dt.strftime('%d %B в %H:%M')}"
        try:
            app = QApplication.instance()
            if app:
                for widget in app.topLevelWidgets():
                    if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                        widget.comm.append_text.emit("ai", speak_msg)
                        widget.comm.speak_text.emit(speak_msg)  # ✅ Озвучка через сигнал
                        widget.comm.refresh_panel.emit()
                        break
            else:
                style.speak(speak_msg)
        except Exception:
            style.speak(speak_msg)
        
        return reminder_id
    except Exception as e:
        err_msg = f"Ошибка: {e}"
        try:
            app = QApplication.instance()
            if app:
                for widget in app.topLevelWidgets():
                    if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                        widget.comm.append_text.emit("sys", err_msg)
                        widget.comm.speak_text.emit(err_msg)
                        break
        except Exception:
            style.speak(err_msg)
        return None

def list_reminders():
    memory = load_memory()
    reminders = [r for r in memory.get("reminders", []) if not r.get("done")]
    if not reminders:
        msg = "Нет активных напоминаний"
    else:
        reminders.sort(key=lambda x: x.get("datetime", ""))
        parts = [f"У вас {len(reminders)} напоминаний:"]
        for i, r in enumerate(reminders[:10], 1):
            try:
                dt = datetime.datetime.strptime(r["datetime"], '%Y-%m-%d %H:%M')
                date_str = dt.strftime('%d %B в %H:%M')
            except Exception:
                date_str = r["datetime"]
            parts.append(f"{i}. {r['text']} — {date_str}")
        msg = "\n".join(parts)
    
    # ✅ Озвучка через сигнал
    try:
        app = QApplication.instance()
        if app:
            for widget in app.topLevelWidgets():
                if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                    widget.comm.append_text.emit("ai", msg)
                    widget.comm.speak_text.emit(msg)
                    break
    except Exception:
        style.speak(msg)

def delete_reminder(index):
    memory = load_memory()
    reminders = [r for r in memory.get("reminders", []) if not r.get("done")]
    reminders.sort(key=lambda x: x.get("datetime", ""))
    if 1 <= index <= len(reminders):
        target = reminders[index - 1]
        memory["reminders"] = [r for r in memory["reminders"] if r["id"] != target["id"]]
        save_memory(memory)
        msg = f"Напоминание '{target['text']}' удалено"
        try:
            app = QApplication.instance()
            if app:
                for widget in app.topLevelWidgets():
                    if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                        widget.comm.append_text.emit("ai", msg)
                        widget.comm.speak_text.emit(msg)
                        widget.comm.refresh_panel.emit()
                        break
        except Exception:
            style.speak(msg)
    else:
        msg = "Неверный номер"
        try:
            app = QApplication.instance()
            if app:
                for widget in app.topLevelWidgets():
                    if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                        widget.comm.append_text.emit("sys", msg)
                        widget.comm.speak_text.emit(msg)
                        break
        except Exception:
            style.speak(msg)

def reminders_scheduler(gui_instance):
    """✅ ИСПРАВЛЕНО: озвучка через сигнал GUI — не блокирует"""
    while True:
        try:
            memory = load_memory()
            now = datetime.datetime.now()
            triggered = False
            
            for reminder in memory.get("reminders", []):
                if reminder.get("done"): continue
                try:
                    target_dt = datetime.datetime.strptime(reminder["datetime"], '%Y-%m-%d %H:%M')
                    if now >= target_dt:
                        text = reminder["text"]
                        msg = f"⏰ НАПОМИНАНИЕ: {text}"
                        
                        if gui_instance:
                            try:
                                gui_instance.comm.append_text.emit("sys", msg)
                                gui_instance.comm.speak_text.emit(f"Напоминание: {text}")  # ✅ Через сигнал
                                gui_instance.comm.refresh_panel.emit()
                            except Exception: pass
                        
                        # ✅ Показываем уведомление Windows
                        try:
                            from winotify import Notification
                            toast = Notification(app_id="CAGI", title="⏰ Напоминание", msg=text)
                            toast.show()
                        except Exception: pass
                        
                        reminder["done"] = True
                        triggered = True
                except Exception: continue
            
            if triggered:
                save_memory(memory)
        except Exception as e:
            print(f"Scheduler error: {e}")
        time.sleep(30)
        
# --- 🎬 СЦЕНАРИИ ---
def add_scenario(trigger, description):
    memory = load_memory()
    if "scenarios" not in memory: memory["scenarios"] = {}
    memory["scenarios"][trigger.lower().strip()] = {
        "description": description, "created": datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    }
    save_memory(memory)
    msg = f"Сценарий '{trigger}' создан"
    try:
        app = QApplication.instance()
        if app:
            for widget in app.topLevelWidgets():
                if isinstance(widget, JarvisGUI) and hasattr(widget, 'comm'):
                    widget.comm.append_text.emit("ai", msg)
                    widget.comm.speak_text.emit(msg)
                    widget.comm.refresh_panel.emit()
                    break
    except Exception:
        style.speak(msg)

def list_scenarios():
    memory = load_memory()
    scenarios = memory.get("scenarios", {})
    if not scenarios:
        style.speak("Нет сценариев")
        return
    style.speak(f"У вас {len(scenarios)} сценариев:")
    for i, (trigger, data) in enumerate(scenarios.items(), 1):
        style.speak(f"{i}. '{trigger}'")

def delete_scenario(trigger):
    memory = load_memory()
    trigger = trigger.lower().strip()
    if trigger in memory.get("scenarios", {}):
        del memory["scenarios"][trigger]
        save_memory(memory)
        style.speak(f"Сценарий '{trigger}' удалён")
    else:
        style.speak(f"Сценарий '{trigger}' не найден")

def check_scenario(text):
    memory = load_memory()
    scenarios = memory.get("scenarios", {})
    text_lower = text.lower().strip()
    for trigger in scenarios.keys():
        if trigger == text_lower or text_lower.endswith(trigger) or text_lower.startswith(trigger):
            return trigger
    return None

def run_scenario(trigger):
    memory = load_memory()
    trigger = trigger.lower().strip()
    scenarios = memory.get("scenarios", {})
    target = None
    for t, data in scenarios.items():
        if t == trigger or trigger in t or t in trigger:
            target = (t, data)
            break
    if not target: return None
    trigger_name, data = target
    description = data.get("description", "")
    style.speak(f"Запускаю сценарий '{trigger_name}'")
    if any(kw in description for kw in ['(', ')', '=', ';', 'launch_', 'login_', 'say(']):
        return ("code", description)
    else:
        return ("ai", description)

# --- 📊 СИСТЕМНАЯ ИНФОРМАЦИЯ ---
def system_info():
    try:
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\')
        info = f"Процессор {cpu}%. ОЗУ {ram.percent}%, {ram.used // (1024**3)} из {ram.total // (1024**3)} ГБ. Диск C {disk.percent}%."
        style.speak(info)
    except Exception as e:
        style.speak(f'Ошибка: {e}')

# --- 📖 ПОМОЩЬ ---
def show_help():
    style.speak("Показываю все возможности")
    return style.HELP_TEXT

# --- ⚡ БЫСТРЫЕ КОМАНДЫ ---
def process_fast_command(text):
    text_lower = text.lower().strip()
    
    m = re.search(r'громк.*?(\d+)', text_lower)
    if m:
        change_volume('set', int(m.group(1)))
        return f"say('Громкость {m.group(1)}%')"
    if 'громче' in text_lower:
        change_volume('up')
        return "say('Громкость увеличена')"
    if 'тише' in text_lower:
        change_volume('down')
        return "say('Громкость уменьшена')"
    
    m = re.search(r'ярк.*?(\d+)', text_lower)
    if m:
        sbc.set_brightness(int(m.group(1)))
        return f"say('Яркость {m.group(1)}%')"
    
    if 'пауза' in text_lower or 'плей' in text_lower:
        media_play_pause(); return None
    if 'следующ' in text_lower:
        media_next(); return None
    
    if 'открой ютуб' in text_lower:
        query = text_lower.replace('открой ютуб', '').strip()
        if query:
            open_youtube(query)
        else:
            webbrowser.open('https://www.youtube.com')
            style.speak("Открываю YouTube")
        return None
    
    if 'открой папку' in text_lower or 'открой загрузки' in text_lower or 'открой документы' in text_lower:
        folder = text_lower.replace('открой папку', '').replace('открой', '').strip()
        if folder:
            open_folder(folder)
        else:
            subprocess.Popen(["explorer.exe"])
            style.speak("Открываю проводник")
        return None
    
    if 'новая вкладка' in text_lower:
        browser_new_tab(); return None
    if 'закрой вкладку' in text_lower:
        browser_close_tab(); return None
    if 'обнови страницу' in text_lower:
        browser_refresh(); return None
    if 'полный экран' in text_lower:
        browser_fullscreen(); return None
    
    if 'тест скорости' in text_lower or 'скорость интернета' in text_lower:
        speedtest(); return None
    if 'мой ip' in text_lower or 'мой айпи' in text_lower:
        get_ip_info(); return None
    
    if 'сверни все' in text_lower:
        minimize_all_windows()
        return "say('Сворачиваю все окна')"
    if 'покажи нагрузку' in text_lower:
        system_info(); return None
    if 'видеокарта' in text_lower or 'gpu' in text_lower:
        gpu_info(); return None
    if 'скриншот' in text_lower:
        take_screenshot(); return None
    if 'заблокируй экран' in text_lower:
        lock_screen(); return None
    if 'выключи компьютер' in text_lower:
        shutdown_pc(); return None
    if 'перезагрузи' in text_lower:
        restart_pc(); return None
    if 'помощь' in text_lower:
        return f"say('''{show_help()}''')"
    if 'покажи напоминания' in text_lower:
        list_reminders(); return None
    if 'покажи сценарии' in text_lower:
        list_scenarios(); return None
    if 'сканируй игры' in text_lower:
        scan_games()
        return "say('Сканирование завершено')"
    
    return None# --- 🎬 ДИАЛОГ СОЗДАНИЯ СЦЕНАРИЯ ---
class ScenarioDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Создать сценарий")
        self.resize(600, 400)
        self.setStyleSheet("""
            QDialog { background-color: #0B0F19; }
            QLabel { color: #9CA3AF; font-size: 13px; }
            QLineEdit, QTextEdit { background-color: #111827; color: #00FFCC; border: 1px solid #1F2937; border-radius: 6px; padding: 8px; }
            QPushButton { background-color: #00FFCC; color: #0B0F19; font-weight: bold; border-radius: 6px; padding: 10px 20px; }
        """)
        
        layout = QVBoxLayout()
        
        trigger_label = QLabel("🔑 КОМАНДА:")
        trigger_label.setStyleSheet("font-weight: bold; color: #00FFCC;")
        layout.addWidget(trigger_label)
        
        self.trigger_field = QLineEdit()
        self.trigger_field.setPlaceholderText("Например: я дома")
        layout.addWidget(self.trigger_field)
        
        desc_label = QLabel("📝 СЦЕНАРИЙ:")
        desc_label.setStyleSheet("font-weight: bold; color: #00FFCC; margin-top: 10px;")
        layout.addWidget(desc_label)
        
        self.desc_field = QTextEdit()
        self.desc_field.setPlaceholderText("Пример:\nlaunch_application('steam')\nlogin_to_account('steam', 'святой атеист')")
        layout.addWidget(self.desc_field)
        
        button_layout = QHBoxLayout()
        create_btn = QPushButton("✅ СОЗДАТЬ")
        cancel_btn = QPushButton("❌ ОТМЕНА")
        
        self.result = None
        
        def on_create():
            trigger = self.trigger_field.text().strip()
            desc = self.desc_field.toPlainText().strip()
            if trigger and desc:
                self.result = (trigger, desc)
                self.accept()
        
        create_btn.clicked.connect(on_create)
        cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(create_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)

# --- 🎨 GUI ---
class Communicate(QObject):
    append_text = pyqtSignal(str, str)
    refresh_panel = pyqtSignal()
    speak_text = pyqtSignal(str)  # ✅ НОВЫЙ СИГНАЛ для озвучки из любого потока

class JarvisGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.comm = Communicate()
        self.comm.append_text.connect(self.update_log)
        self.comm.refresh_panel.connect(self.refresh_right_panel)
        self.comm.speak_text.connect(style.speak)  # ✅ Озвучка через сигнал
        self.init_ui()
        scan_games()
        threading.Thread(target=reminders_scheduler, args=(self,), daemon=True).start()
        threading.Thread(target=self.voice_listener, daemon=True).start()

    def init_ui(self):
        self.setWindowTitle("CAGI - AI Desktop Intelligence System")
        self.resize(1100, 700)
        self.setStyleSheet(style.THEME_STYLESHEET)
        
        central_widget = QWidget()
        main_layout = QHBoxLayout()
        
        left_layout = QVBoxLayout()
        admin_mark = "🛡️ АДМИНИСТРАТОР" if ADMIN_STATUS else "⚠️ БЕЗ ПРАВ"
        self.status_label = QLabel(f"🤖 СИСТЕМА: АКТИВНА | {admin_mark} | 🔑 CAGI")
        self.status_label.setStyleSheet("font-size: 12px; font-weight: bold; color: #00FFCC;")
        left_layout.addWidget(self.status_label)
        
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        left_layout.addWidget(self.log_area)
        
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Введите приказ... (например: 'открой ютуб котики')")
        self.input_field.returnPressed.connect(self.send_text_command)
        self.send_btn = QPushButton("ВЫПОЛНИТЬ")
        self.send_btn.clicked.connect(self.send_text_command)
        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.send_btn)
        left_layout.addLayout(input_layout)
        
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(10, 0, 0, 0)
        
        calendar_label = QLabel("📅 КАЛЕНДАРЬ")
        calendar_label.setStyleSheet("font-weight: bold; color: #9CA3AF;")
        right_layout.addWidget(calendar_label)
        
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setMinimumHeight(200)
        self.calendar.setMaximumHeight(220)
        right_layout.addWidget(self.calendar)
        
        reminders_label = QLabel("⏰ НАПОМИНАНИЯ")
        reminders_label.setStyleSheet("font-weight: bold; color: #9CA3AF; margin-top: 5px;")
        right_layout.addWidget(reminders_label)
        
        self.reminders_area = QTextEdit()
        self.reminders_area.setReadOnly(True)
        self.reminders_area.setMaximumHeight(130)
        self.reminders_area.setStyleSheet("background-color: #0E131F; color: #FFD700; border: 1px solid #111827; font-size: 11px;")
        right_layout.addWidget(self.reminders_area)
        
        scenarios_header = QHBoxLayout()
        scenarios_label = QLabel("🎬 СЦЕНАРИИ")
        scenarios_label.setStyleSheet("font-weight: bold; color: #9CA3AF;")
        scenarios_header.addWidget(scenarios_label)
        
        self.add_scenario_btn = QPushButton("+ СОЗДАТЬ")
        self.add_scenario_btn.setMaximumWidth(120)
        self.add_scenario_btn.clicked.connect(self.create_scenario)
        scenarios_header.addWidget(self.add_scenario_btn)
        right_layout.addLayout(scenarios_header)
        
        self.scenarios_area = QTextEdit()
        self.scenarios_area.setReadOnly(True)
        self.scenarios_area.setStyleSheet("background-color: #0E131F; color: #9CA3AF; border: 1px solid #111827; font-size: 11px;")
        right_layout.addWidget(self.scenarios_area)
        
        help_label = QLabel("💡 ПОДСКАЗКИ")
        help_label.setStyleSheet("font-weight: bold; color: #9CA3AF; margin-top: 5px;")
        right_layout.addWidget(help_label)
        
        self.help_area = QTextEdit()
        self.help_area.setReadOnly(True)
        self.help_area.setStyleSheet("background-color: #0E131F; color: #00FFCC; border: 1px solid #111827; font-size: 10px;")
        self.help_area.setPlainText(style.HELP_TEXT)
        right_layout.addWidget(self.help_area)
        
        left_widget = QWidget(); left_widget.setLayout(left_layout)
        right_widget = QWidget(); right_widget.setLayout(right_layout)
        
        main_layout.addWidget(left_widget, stretch=6)
        main_layout.addWidget(right_widget, stretch=4)
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)
        
        self.refresh_right_panel()
        self.highlight_calendar_dates()
        
        self.log_area.append("[СИСТЕМА]: Инициализация завершена.")
        self.log_area.append(f"[СИСТЕМА]: Статус: {admin_mark}")

    def refresh_right_panel(self):
        memory = load_memory()
        reminders = [r for r in memory.get("reminders", []) if not r.get("done")]
        reminders.sort(key=lambda x: x.get("datetime", ""))
        
        if not reminders:
            self.reminders_area.setText("Нет активных напоминаний")
        else:
            text = ""
            for i, r in enumerate(reminders[:8], 1):
                try:
                    dt = datetime.datetime.strptime(r["datetime"], '%Y-%m-%d %H:%M')
                    date_str = dt.strftime('%d.%m %H:%M')
                except Exception:
                    date_str = r["datetime"]
                text += f"{i}. [{date_str}] {r['text']}\n"
            self.reminders_area.setText(text)
        
        scenarios = memory.get("scenarios", {})
        if not scenarios:
            self.scenarios_area.setText("Нет сценариев")
        else:
            text = ""
            for trigger in scenarios.keys():
                text += f"▶ '{trigger}'\n"
            self.scenarios_area.setText(text)
        
        self.highlight_calendar_dates()

    def highlight_calendar_dates(self):
        try:
            memory = load_memory()
            dates_with_reminders = set()
            for r in memory.get("reminders", []):
                if r.get("done"): continue
                try:
                    dt = datetime.datetime.strptime(r["datetime"], '%Y-%m-%d %H:%M')
                    dates_with_reminders.add(QDate(dt.year, dt.month, dt.day))
                except Exception: pass
            
            default_fmt = QTextCharFormat()
            min_date = self.calendar.minimumDate()
            max_date = self.calendar.maximumDate()
            current = min_date
            while current <= max_date:
                self.calendar.setDateTextFormat(current, default_fmt)
                current = current.addDays(1)
            
            highlight_fmt = QTextCharFormat()
            highlight_fmt.setBackground(QBrush(QColor('#00FFCC')))
            highlight_fmt.setForeground(QBrush(QColor('#0B0F19')))
            
            for qdate in dates_with_reminders:
                try: self.calendar.setDateTextFormat(qdate, highlight_fmt)
                except Exception: pass
        except Exception as e:
            print(f"Calendar error: {e}")

    def create_scenario(self):
        dialog = ScenarioDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result:
            trigger, description = dialog.result
            add_scenario(trigger, description)
            self.comm.append_text.emit("sys", f"✅ Сценарий '{trigger}' создан")

    def update_log(self, sender, text):
        if sender == "user": self.log_area.append(f"<font color='#FFFFFF'><b>Вы:</b> {text}</font>")
        elif sender == "sys": self.log_area.append(f"<font color='#FF5555'><i>{text}</i></font>")
        elif sender == "ai": self.log_area.append(f"<font color='#00FFCC'><b>CAGI:</b> {text}</font>")

    def send_text_command(self):
        text = self.input_field.text().strip()
        if text:
            self.input_field.clear()
            self.comm.append_text.emit("user", text)
            threading.Thread(target=self.process_pipeline, args=(text,), daemon=True).start()

    def process_pipeline(self, text):
        style.stop_speaking()
        
        fast_result = process_fast_command(text)
        if fast_result is not None:
            self.comm.append_text.emit("sys", "⚡ Быстрая команда")
            def run_fast():
                try:
                    def say_in_gui(t):
                        self.comm.append_text.emit("ai", t)
                        style.speak(t)
                    context = self._build_context(say_in_gui)
                    exec(fast_result, context)
                except Exception as e:
                    self.comm.append_text.emit("sys", f"Ошибка: {e}")
            threading.Thread(target=run_fast, daemon=True).start()
            return
        
        scenario_trigger = check_scenario(text)
        if scenario_trigger:
            self.comm.append_text.emit("sys", f"🎬 Запуск сценария: {scenario_trigger}")
            result = run_scenario(scenario_trigger)
            if result:
                action_type, content = result
                def run_scenario_code():
                    try:
                        def say_in_gui(t):
                            self.comm.append_text.emit("ai", t)
                            style.speak(t)
                        context = self._build_context(say_in_gui)
                        if action_type == "code":
                            exec(content, context)
                        else:
                            code = ai.analyze_request(content)
                            if code:
                                code = ai.clean_code_response(code)
                                exec(code, context)
                    except Exception as e:
                        self.comm.append_text.emit("sys", f"Ошибка сценария: {e}")
                threading.Thread(target=run_scenario_code, daemon=True).start()
                return
        
        self.comm.append_text.emit("sys", "🧠 Обработка ИИ...")
        
        def run_ai():
            try:
                python_code = ai.analyze_request(text)
                def say_in_gui(t):
                    self.comm.append_text.emit("ai", t)
                    style.speak(t)
                context = self._build_context(say_in_gui)
                if python_code:
                    python_code = python_code.strip()
                    if python_code.startswith("```"):
                        lines = python_code.split('\n')
                        if lines[0].startswith("```"): lines = lines[1:]
                        if lines and lines[-1].startswith("```"): lines = lines[:-1]
                        python_code = '\n'.join(lines).strip()
                    exec(python_code, context)
            except Exception as e:
                self.comm.append_text.emit("sys", f"Ошибка: {e}")
                try: say_in_gui(f"Сэр, ошибка: {str(e)}")
                except: pass
        
        threading.Thread(target=run_ai, daemon=True).start()

    def _build_context(self, say_fn):
        import json as json_mod
        return {
            "os": os, "sys": sys, "time": time, "subprocess": subprocess,
            "webbrowser": webbrowser, "json": json_mod, "requests": requests,
            "pyautogui": pyautogui, "keyboard": keyboard, "psutil": psutil,
            "sbc": sbc, "style": style, "say": say_fn, "datetime": datetime,
            "change_volume": change_volume,
            "launch_application": launch_application, "close_application": close_application,
            "find_and_launch_any_app": find_and_launch_any_app,
            "open_folder": open_folder, "open_youtube": open_youtube,
            "login_to_account": login_to_account, "add_account": lambda *a: None,
            "delete_account": lambda *a: None, "list_accounts": lambda *a: None,
            "list_steam_accounts": list_steam_accounts, "switch_steam_account": switch_steam_account,
            "list_battlenet_accounts": list_battlenet_accounts, "switch_battlenet_account": switch_battlenet_account,
            "scan_games": scan_games, "launch_game": launch_game,
            "browser_open": browser_open, "browser_search": browser_search,
            "browser_new_tab": browser_new_tab, "browser_close_tab": browser_close_tab,
            "browser_next_tab": browser_next_tab, "browser_prev_tab": browser_prev_tab,
            "browser_refresh": browser_refresh, "browser_back": browser_back,
            "browser_forward": browser_forward, "browser_find": browser_find,
            "browser_fullscreen": browser_fullscreen, "browser_downloads": browser_downloads,
            "browser_bookmarks": browser_bookmarks, "browser_clear_history": browser_clear_history,
            "media_play_pause": media_play_pause, "media_next": media_next, "media_prev": media_prev,
            "speedtest": speedtest, "ping_site": ping_site,
            "wifi_info": wifi_info, "get_ip_info": get_ip_info,
            "system_info": system_info, "gpu_info": gpu_info, "clean_disk": clean_disk,
            "change_wallpaper": change_wallpaper, "open_settings": open_settings,
            "lock_screen": lock_screen, "shutdown_pc": shutdown_pc,
            "restart_pc": restart_pc, "sleep_pc": sleep_pc,
            "show_notification": show_notification,
            "create_folder": create_folder, "find_file": find_file,
            "list_files": list_files, "delete_file": delete_file, "archive_folder": archive_folder,
            "minimize_all_windows": minimize_all_windows, "focus_window": focus_window,
            "move_window": move_window, "resize_window": resize_window,
            "take_screenshot": take_screenshot, "ocr_screen": ocr_screen,
            "copy_to_clipboard": copy_to_clipboard, "get_clipboard": get_clipboard,
            "click_at": click_at, "type_text": type_text, "press_key": press_key, "hotkey": hotkey,
            "interactive_browse": interactive_browse,
            "show_help": show_help,
            "add_reminder": add_reminder, "list_reminders": list_reminders, "delete_reminder": delete_reminder,
            "add_scenario": add_scenario, "list_scenarios": list_scenarios, "delete_scenario": delete_scenario,
            "auth": auth,
        }

    def voice_listener(self):
        recognizer = sr.Recognizer()
        microphone = sr.Microphone()
        
        # ✅ РАСШИРЕННЫЙ список wake words — Google слышит "саджи" по-разному
        wake_words = [
            "саджи", "саджей", "саджи ", "саджи.",
            "sadji", "sadge", "saggi", "saggy",
            "cagi", "caggy", "kagi", "kagee",
            "кейджи", "кэйджи", "каги", "каgee",
            "джарвис", "jarvis",
            "caggy", "cagee"
        ]
        
        with microphone as source:
            recognizer.adjust_for_ambient_noise(source, duration=1)
            recognizer.pause_threshold = 0.8  # ✅ Быстрее реагирует
            recognizer.energy_threshold = 200  # ✅ Меньше ложных срабатываний
            
            while True:
                try:
                    audio = recognizer.listen(source, phrase_time_limit=7, timeout=3)
                    raw_text = recognizer.recognize_google(audio, language="ru-RU").strip()
                    
                    if raw_text:
                        text_lower = raw_text.lower()
                        
                        # ✅ Проверяем wake word
                        wake_found = None
                        for wake in wake_words:
                            if wake in text_lower:
                                wake_found = wake
                                break
                        
                        if wake_found:
                            # ✅ Убираем wake word из команды
                            clean_command = text_lower
                            for wake in wake_words:
                                clean_command = clean_command.replace(wake, "")
                            clean_command = clean_command.strip().strip(',').strip('.').strip()
                            
                            if clean_command:
                                self.comm.append_text.emit("user", f"(Голос) {clean_command}")
                                self.process_pipeline(clean_command)
                            else:
                                # Если сказал только "Саджи" без команды — спрашиваем
                                self.comm.append_text.emit("sys", "🎤 Слушаю...")
                                style.speak("Слушаю, сэр")
                                
                except sr.WaitTimeoutError:
                    # ✅ Нормально — просто не было речи
                    pass
                except sr.UnknownValueError:
                    # ✅ Нормально — не разобрал речь
                    pass
                except sr.RequestError as e:
                    # ✅ Проблема с Google API
                    print(f"Speech recognition service error: {e}")
                except Exception as e:
                    print(f"Voice listener error: {e}")
                    
def main():
    try:
        print("[CAGI] Запуск системы...")
        
        print("[CAGI] Инициализация базы данных авторизации...")
        auth.init_auth_db()
        
        print("[CAGI] Создание интерфейса...")
        app = QApplication(sys.argv)
        
        print("[CAGI] Запуск окна авторизации...")
        auth_dialog = auth.AuthDialog()
        result = auth_dialog.exec()
        
        if result != auth.QDialog.DialogCode.Accepted:
            print("[CAGI] Авторизация отклонена. Выход.")
            sys.exit(0)
        
        print(f"[CAGI] ✅ Авторизация успешна. Пользователь: {auth_dialog.accepted_description}")
        
        print("[CAGI] Запуск Ollama...")
        threading.Thread(target=start_ollama_if_needed, daemon=True).start()
        
        playwright_path = os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright")
        if not os.path.exists(playwright_path):
            try: 
                subprocess.run(["python", "-m", "playwright", "install", "chromium"], check=True)
            except Exception as e:
                print(f"[WARNING] Playwright install error: {e}")
        
        print("[CAGI] Запуск главного интерфейса...")
        gui = JarvisGUI()
        gui.show()
        style.speak(f"Авторизация успешна. Все системы активны, сэр.")
        
        print("[CAGI] 🚀 Система полностью запущена!")
        sys.exit(app.exec())
        
    except Exception as e:
        print(f"\n{'='*50}")
        print(f"[CAGI CRITICAL ERROR] {e}")
        print(f"{'='*50}\n")
        import traceback
        traceback.print_exc()
        
        try:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(None, "Критическая ошибка", 
                               f"Ошибка запуска CAGI:\n\n{str(e)}\n\nПроверьте консоль для деталей.")
        except Exception:
            pass
        
        sys.exit(1)

if __name__ == "__main__":
    main()
