import os
import sys
import subprocess
import time
import webbrowser
import json
import queue
import threading
import pyautogui
import keyboard
import requests
import psutil
import screen_brightness_control as sbc
import speech_recognition as sr
import ctypes  # Для запроса прав администратора

from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit, QPushButton, QLabel
from PyQt6.QtCore import pyqtSignal, QObject

import ai
import style

from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

if not is_admin():
    # Перезапускаем скрипт с правами администратора
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit(0)

DB_PATH = "games_base.json"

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

def load_db():
    with open(DB_PATH, "r", encoding="utf-8") as f: return json.load(f)

def save_db(data):
    with open(DB_PATH, "w", encoding="utf-8") as f: json.dump(data, f, indent=4, ensure_ascii=False)


def start_ollama_if_needed():
    try:
        output = subprocess.check_output('tasklist /FI "IMAGENAME eq ollama.exe"', shell=True).decode('cp866')
        if "ollama.exe" in output: return
    except Exception: pass
    try:
        subprocess.Popen(["ollama", "serve"], creationflags=0x08000000)
        time.sleep(2)
    except Exception: pass

def change_volume(action, level=None):
    try:
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        current_volume = volume.GetMasterVolumeLevelScalar()
        if action == "set" and level is not None: 
            volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level / 100.0)), None)
        elif action == "up": 
            volume.SetMasterVolumeLevelScalar(min(1.0, current_volume + 0.1), None)
        elif action == "down": 
            volume.SetMasterVolumeLevelScalar(max(0.0, current_volume - 0.1), None)
    except Exception: pass

def launch_application(app_name):
    app_name = app_name.lower()
    uri_shortcuts = {"steam": "steam://open/main", "discord": "discord://", "telegram": "tg://"}
    if app_name in uri_shortcuts:
        res = os.system(f"start {uri_shortcuts[app_name]}")
        if res == 0: return
    paths = {
        "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"],
        "discord": [os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")],
        "steam": [r"C:\Program Files (x86)\Steam\steam.exe", r"C:\Program Files\Steam\steam.exe"],
        "notepad": ["notepad.exe"]
    }
    if app_name in paths:
        for path in paths[app_name]:
            if "Update.exe" in path and app_name == "discord":
                subprocess.Popen([path, "--processStart", "Discord.exe"])
                return
            if os.path.exists(path) or path == "notepad.exe":
                subprocess.Popen([path])
                return
    os.system(f"start {app_name}")

def close_application(app_name):
    app_name = app_name.lower()
    process_map = {
        "chrome": "chrome.exe", "steam": "steam.exe", "discord": "Discord.exe",
        "проводник": "explorer.exe", "explorer": "explorer.exe",
        "блокнот": "notepad.exe", "notepad": "notepad.exe", "cagi": "python.exe"
    }
    target_process = process_map.get(app_name, app_name)
    if app_name == "cagi":
        style.speak("Отключаю системы, сэр.")
        time.sleep(1)
        QApplication.quit()
        sys.exit(0)
    killed = False
    for proc in psutil.process_iter(['name']):
        try:
            if proc.info['name'] and proc.info['name'].lower() == target_process.lower():
                proc.kill()
                killed = True
        except (psutil.NoSuchProcess, psutil.AccessDenied): continue
    if target_process.lower() == "explorer.exe" and killed:
        time.sleep(1)
        subprocess.Popen(["explorer.exe"])

def autonomous_web_downloader(app_name, search_query):
    style.speak(f"Запускаю автономный поиск программы {app_name}")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            page = browser.new_page()
            page.goto(f"https://yandex.ru{search_query}")
            page.wait_for_timeout(2000)
            first_link = page.locator("main >> h2 a").first
            if not first_link:
                browser.close()
                return "Официальный сайт не найден."
            first_link.click()
            page.wait_for_timeout(4000)
            links = page.locator("a, button, [role='button']").all()
            discovered_elements = []
            for idx, el in enumerate(links[:60]):
                try:
                    text = el.inner_text().strip()
                    if text and (len(text) > 2):
                        discovered_elements.append({
                            "index": idx, "text": text,
                            "id": el.get_attribute("id") or "",
                            "class": el.get_attribute("class") or "",
                            "href": el.get_attribute("href") or ""
                        })
                except Exception: continue
            target_index = ai.choose_click_target(discovered_elements, app_name)
            if target_index != -1:
                links[target_index].click()
                page.wait_for_timeout(5000)
                browser.close()
                return f"Скрипт скачивания {app_name} запущен."
            browser.close()
            return "Кнопка загрузки не найдена."
    except Exception as e: return f"Ошибка: {e}"

def add_launcher(name, exe_path, library_path):
    db = load_db()
    db["launchers"][name.lower()] = {"exe": exe_path, "lib": library_path}
    save_db(db)
    scan_games()
    style.speak(f"Лаунчер {name} успешно интегрирован.")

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
                        exe_files = [f for f in files if f.endswith(".exe") and not "crash" in f.lower()]
                        if exe_files:
                            target_exe_name = exe_files[0]
                            db["installed_games"][item.lower()] = {
                                "name": item, "exe": os.path.join(root, target_exe_name), "launcher": launcher
                            }
                            break
    save_db(db)
    if QApplication.instance() and QApplication.instance().activeWindow():
        try: QApplication.instance().activeWindow().refresh_games_list_ui()
        except Exception: pass
    return f"Сканирование завершено. Игр в базе: {len(db['installed_games'])}"

def launch_game(game_name):
    db = load_db()
    game_key = game_name.lower()
    if game_key in db["installed_games"]:
        os.startfile(db["installed_games"][game_key]["exe"])
        return f"Запускаю игру {db['installed_games'][game_key]['name']}."
    for key, info in db["installed_games"].items():
        if game_key in key:
            os.startfile(info["exe"])
            return f"Запускаю похожую игру: {info['name']}."
    return f"Игра {game_name} не найдена."

class Communicate(QObject):
    append_text = pyqtSignal(str, str)

class JarvisGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.comm = Communicate()
        self.comm.append_text.connect(self.update_log)
        self.init_ui()
        scan_games()
        threading.Thread(target=self.voice_listener, daemon=True).start()

    def init_ui(self):
        self.setWindowTitle("CAGI - AI Desktop Intelligence System")
        self.resize(900, 650)
        self.setStyleSheet(style.THEME_STYLESHEET)
        
        central_widget = QWidget()
        main_layout = QHBoxLayout()
        
        left_layout = QVBoxLayout()
        self.status_label = QLabel("🤖 СИСТЕМА: АКТИВНА (АДМИН) | 🔑 СЛОВО АКТИВАЦИИ: CAGI")
        self.status_label.setStyleSheet("font-size: 12px; font-weight: bold; color: #00FFCC;")
        left_layout.addWidget(self.status_label)
        
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        left_layout.addWidget(self.log_area)
        
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Введите приказ для систем CAGI...")
        self.input_field.returnPressed.connect(self.send_text_command)
        self.send_btn = QPushButton("ВЫПОЛНИТЬ")
        self.send_btn.clicked.connect(self.send_text_command)
        
        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.send_btn)
        left_layout.addLayout(input_layout)
        
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(10, 0, 0, 0)
        
        db_label = QLabel("📂 БАЗА ДАННЫХ ИГР И СИСТЕМ")
        db_label.setStyleSheet("font-weight: bold; color: #9CA3AF;")
        right_layout.addWidget(db_label)
        
        self.games_area = QTextEdit()
        self.games_area.setReadOnly(True)
        self.games_area.setStyleSheet("background-color: #0E131F; color: #9CA3AF; border: 1px solid #111827;")
        right_layout.addWidget(self.games_area)
        
        left_widget = QWidget()
        left_widget.setLayout(left_layout)
        right_widget = QWidget()
        right_widget.setLayout(right_layout)
        
        main_layout.addWidget(left_widget, stretch=7)
        main_layout.addWidget(right_widget, stretch=3)
        
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)
        self.refresh_games_list_ui()
        self.log_area.append("[СИСТЕМА]: Инициализация интерфейса ядра CAGI завершена успешно.\n")

    def refresh_games_list_ui(self):
        """Обновляет список игр на экране из файла JSON"""
        try:
            db = load_db()
            games = db.get("installed_games", {})
            if not games:
                self.games_area.setText("Игры не найдены.\nСкажите: 'CAGI, сканируй игры'")
                return
            text = f"Всего в базе: {len(games)}\n\n"
            for key, info in games.items():
                text += f"• {info['name']} [{info['launcher'].upper()}]\n"
            self.games_area.setText(text)
        except Exception:
            self.games_area.setText("Не удалось обновить список.")

    def update_log(self, sender, text):
        if sender == "user": 
            self.log_area.append(f"<font color='#FFFFFF'><b>Вы:</b> {text}</font>")
        elif sender == "sys": 
            self.log_area.append(f"<font color='#FF5555'><i>[Система]: {text}</i></font>")
        elif sender == "ai": 
            self.log_area.append(f"<font color='#00FFCC'><b>CAGI:</b> {text}</font>")

    def send_text_command(self):
        text = self.input_field.text().strip()
        if text:
            self.input_field.clear()
            self.comm.append_text.emit("user", text)
            threading.Thread(target=self.process_pipeline, args=(text,), daemon=True).start()

    def process_pipeline(self, text):
        style.stop_speaking()
        python_code = ai.analyze_request(text)
        if python_code:
            try:
                # Встроенная функция вывода речи и текста, безопасная для Qt-потоков
                def say_in_gui(text_to_say):
                    self.comm.append_text.emit("ai", text_to_say)
                    style.speak(text_to_say)

                # Исправление ошибки: явно импортируем json и передаем его в контекст exec
                import json as json_mod
                context = {
                    "os": os, "sys": sys, "time": time, "subprocess": subprocess, "webbrowser": webbrowser,
                    "json": json_mod, "requests": requests, "pyautogui": pyautogui, "keyboard": keyboard,
                    "psutil": psutil, "sbc": sbc, "change_volume": change_volume, "style": style,
                    "add_launcher": add_launcher, "scan_games": scan_games, "launch_game": launch_game,
                    "launch_application": launch_application, "close_application": close_application,
                    "smart_download": autonomous_web_downloader, "say": say_in_gui
                }
                exec(python_code, context)
            except Exception as e:
                self.comm.append_text.emit("sys", f"Ошибка исполнения скрипта ИИ: {e}")

    def voice_listener(self):
        recognizer = sr.Recognizer()
        microphone = sr.Microphone()
        wake_words = ["кейджи", "кэйджи", "каги", "cagi"]
        with microphone as source:
            recognizer.adjust_for_ambient_noise(source, duration=1)
            while True:
                try:
                    audio = recognizer.listen(source, phrase_time_limit=5)
                    raw_text = recognizer.recognize_google(audio, language="ru-RU").strip()
                    if raw_text:
                        text_lower = raw_text.lower()
                        if any(wake in text_lower for wake in wake_words):
                            clean_command = text_lower
                            for wake in wake_words: 
                                clean_command = clean_command.replace(wake, "")
                            clean_command = clean_command.strip()
                            if clean_command:
                                self.comm.append_text.emit("user", f"(Голос) {clean_command}")
                                self.process_pipeline(clean_command)
                except Exception: 
                    pass

def main():
    threading.Thread(target=start_ollama_if_needed, daemon=True).start()
    playwright_path = os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright")
    if not os.path.exists(playwright_path):
        try: 
            subprocess.run(["python", "-m", "playwright", "install", "chromium"], check=True)
        except Exception: 
            pass
    keyboard.add_hotkey('space', style.stop_speaking)
    app = QApplication(sys.argv)
    gui = JarvisGUI()
    gui.show()
    style.speak("Все системы активны, сэр. Жду ваших указаний.")
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
