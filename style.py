import os
import threading
from gtts import gTTS
import pygame

pygame.mixer.init()

THEME_STYLESHEET = """
    QMainWindow {
        background-color: #0B0F19;
    }
    QTextEdit {
        background-color: #111827;
        color: #00FFCC;
        font-family: 'Consolas', monospace;
        font-size: 13px;
        border: 1px solid #1F2937;
        border-radius: 8px;
    }
    QLineEdit {
        background-color: #1F2937;
        color: #FFFFFF;
        font-family: 'Segoe UI', sans-serif;
        font-size: 14px;
        border: 2px solid #374151;
        border-radius: 6px;
        padding: 8px;
    }
    QLineEdit:focus {
        border: 2px solid #00FFCC;
    }
    QPushButton {
        background-color: #00FFCC;
        color: #0B0F19;
        font-weight: bold;
        border-radius: 6px;
        padding: 8px 15px;
    }
    QPushButton:hover {
        background-color: #00CC99;
    }
    QLabel {
        color: #9CA3AF;
        font-family: 'Segoe UI', sans-serif;
    }
"""

def stop_speaking():
    """Мгновенно обрывает воспроизведение речи"""
    if pygame.mixer.music.get_busy():
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
        try:
            if os.path.exists("reply.mp3"): 
                os.remove("reply.mp3")
        except Exception: 
            pass

def _play_audio():
    try:
        pygame.mixer.music.load("reply.mp3")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
        pygame.mixer.music.unload()
        if os.path.exists("reply.mp3"): 
            os.remove("reply.mp3")
    except Exception: 
        pass

def speak(text):
    """Асинхронный запуск синтеза речи"""
    stop_speaking()
    try:
        tts = gTTS(text=text, lang='ru')
        tts.save("reply.mp3")
        threading.Thread(target=_play_audio, daemon=True).start()
    except Exception: 
        pass
