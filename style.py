import os
import sys
import threading
import time
import queue
from gtts import gTTS

# ✅ ПОДАВЛЯЕМ вывод pygame в консоль
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "1"
import pygame

# ✅ Инициализируем микшер только если нужно
_mixer_ok = False
try:
    pygame.mixer.init()
    _mixer_ok = True
except Exception as e:
    print(f"[WARNING] pygame.mixer не инициализирован: {e}")

THEME_STYLESHEET = """
QMainWindow { background-color: #0B0F19; }
QTextEdit { background-color: #111827; color: #00FFCC; font-family: 'Consolas', monospace; font-size: 13px; border: 1px solid #1F2937; border-radius: 8px; }
QLineEdit { background-color: #1F2937; color: #FFFFFF; font-family: 'Segoe UI', sans-serif; font-size: 14px; border: 2px solid #374151; border-radius: 6px; padding: 8px; }
QLineEdit:focus { border: 2px solid #00FFCC; }
QPushButton { background-color: #00FFCC; color: #0B0F19; font-weight: bold; border-radius: 6px; padding: 8px 15px; }
QPushButton:hover { background-color: #00CC99; }
QLabel { color: #9CA3AF; font-family: 'Segoe UI', sans-serif; }
QCalendarWidget { background-color: #111827; color: #00FFCC; border: 1px solid #1F2937; }
"""

HELP_TEXT = """🤖 CAGI — ВСЕ ВОЗМОЖНОСТИ:

🔊 ЗВУК: громкость 50, громче, тише
☀️ ЯРКОСТЬ: яркость 70
🚀 ПРИЛОЖЕНИЯ: открой стим/хром/дискорд/телеграм/блокнот/проводник/battlenet/vkplay/epicgames/gog/ubisoft/ea/riot/rockstar/spotify/obs
📁 ПАПКИ: открой папку [название] (загрузки/документы/рабочий стол)
🎥 ЮТУБ: открой ютуб [запрос]
⏰ НАПОМИНАНИЯ: напомни [что] [когда], покажи напоминания
🎬 СЦЕНАРИИ: создай сценарий, покажи сценарии
🔐 АККАУНТЫ: войди в аккаунт [имя] в стим/battlenet, покажи аккаунты
🎮 ИГРЫ: сканируй игры, запусти игру [название]
🌐 БРАУЗЕР: открой [сайт], найди в гугле, новая вкладка, закрой вкладку
🎵 МУЛЬТИМЕДИА: пауза/плей, следующий/предыдущий трек
🌐 СЕТЬ: тест скорости, пинг [сайт], мой IP
🖥️ СИСТЕМА: нагрузка, видеокарта, заблокируй экран, выключи/перезагрузи
📁 ФАЙЛЫ: создай папку, найди файл
📸 ЭКРАН: скриншот, распознай текст
🎬 ПОИСК: хочу посмотреть фильм [название]
❓ ПОМОЩЬ: помощь, что ты умеешь

🎤 ГОЛОС: Скажи "Саджи" + команда
⌨️ ТЕКСТ: Просто введи команду (без "CAGI")"""

# ✅ ОЧЕРЕДЬ ОЗВУЧКИ
_speak_queue = queue.Queue()
_speak_worker_started = False

def _speak_worker():
    while True:
        try:
            text = _speak_queue.get()
            if text is None:
                break
            _speak_sync(text)
        except Exception as e:
            print(f"Speak worker error: {e}")
        finally:
            _speak_queue.task_done()

def _start_speak_worker():
    global _speak_worker_started
    if not _speak_worker_started:
        threading.Thread(target=_speak_worker, daemon=True).start()
        _speak_worker_started = True

def _speak_sync(text):
    if not _mixer_ok or not text:
        return
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        
        if os.path.exists("reply.mp3"):
            try:
                os.remove("reply.mp3")
            except Exception:
                pass
        
        tts = gTTS(text=text, lang='ru')
        tts.save("reply.mp3")
        pygame.mixer.music.load("reply.mp3")
        pygame.mixer.music.play()
        
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        
        pygame.mixer.music.unload()
    except Exception as e:
        print(f"TTS Error: {e}")
    finally:
        try:
            if os.path.exists("reply.mp3"):
                os.remove("reply.mp3")
        except Exception:
            pass

def stop_speaking():
    if not _mixer_ok:
        return
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
    except Exception:
        pass
    try:
        while not _speak_queue.empty():
            _speak_queue.get_nowait()
            _speak_queue.task_done()
    except Exception:
        pass

def speak(text):
    if not text:
        return
    _start_speak_worker()
    try:
        _speak_queue.put_nowait(text)
    except Exception:
        pass
