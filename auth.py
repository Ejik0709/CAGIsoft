import sqlite3
import os
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                              QLineEdit, QPushButton, QMessageBox)
from PyQt6.QtCore import Qt

DB_AUTH_PATH = "cagi_auth.db"

def init_auth_db():
    """Инициализирует базу данных авторизации"""
    conn = sqlite3.connect(DB_AUTH_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS access_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key_value TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS auth_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key_attempted TEXT,
            success INTEGER,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("SELECT COUNT(*) FROM access_keys")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO access_keys (key_value, description) 
            VALUES (?, ?)
        """, ("123456789012345", "Главный администратор"))
        print(f"[AUTH] Создан тестовый ключ: 123456789012345")
    
    conn.commit()
    conn.close()

def verify_key(key_value):
    """Проверяет ключ в БД"""
    try:
        conn = sqlite3.connect(DB_AUTH_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT description, is_active FROM access_keys 
            WHERE key_value = ?
        """, (key_value,))
        
        result = cursor.fetchone()
        
        success = 0
        if result and result[1] == 1:
            success = 1
            description = result[0]
        else:
            description = None
        
        cursor.execute("""
            INSERT INTO auth_logs (key_attempted, success) 
            VALUES (?, ?)
        """, (key_value, success))
        
        conn.commit()
        conn.close()
        
        return success == 1, description
    except Exception as e:
        print(f"[AUTH ERROR] {e}")
        return False, None

def add_key(key_value, description=""):
    """Добавляет новый ключ"""
    try:
        conn = sqlite3.connect(DB_AUTH_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO access_keys (key_value, description) 
            VALUES (?, ?)
        """, (key_value, description))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False
    except Exception as e:
        print(f"[AUTH ERROR] {e}")
        return False

def deactivate_key(key_value):
    """Деактивирует ключ"""
    try:
        conn = sqlite3.connect(DB_AUTH_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE access_keys SET is_active = 0 WHERE key_value = ?
        """, (key_value,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[AUTH ERROR] {e}")
        return False

def list_keys():
    """Возвращает список всех ключей"""
    try:
        conn = sqlite3.connect(DB_AUTH_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT key_value, description, is_active, created_at FROM access_keys")
        keys = cursor.fetchall()
        conn.close()
        return keys
    except Exception as e:
        print(f"[AUTH ERROR] {e}")
        return []


class AuthDialog(QDialog):
    """Диалог ввода ключа доступа"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔐 CAGI — Авторизация")
        self.resize(500, 250)
        
        # ✅ ИСПРАВЛЕНО для PyQt6
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        
        screen = self.screen()
        if screen:
            screen_geo = screen.geometry()
            x = (screen_geo.width() - self.width()) // 2
            y = (screen_geo.height() - self.height()) // 2
            self.move(x, y)
        
        self.setStyleSheet("""
            QDialog { background-color: #0B0F19; }
            QLabel { color: #9CA3AF; font-family: 'Segoe UI'; }
            QLabel#title { color: #00FFCC; font-size: 18px; font-weight: bold; }
            QLabel#subtitle { color: #6B7280; font-size: 11px; }
            QLineEdit { 
                background-color: #1F2937; 
                color: #00FFCC; 
                font-family: 'Consolas', monospace;
                font-size: 18px;
                letter-spacing: 3px;
                border: 2px solid #374151; 
                border-radius: 8px; 
                padding: 12px;
                text-align: center;
            }
            QLineEdit:focus { border: 2px solid #00FFCC; }
            QPushButton { 
                background-color: #00FFCC; 
                color: #0B0F19; 
                font-weight: bold;
                font-size: 14px;
                border-radius: 8px; 
                padding: 12px 30px;
            }
            QPushButton:hover { background-color: #00CC99; }
            QPushButton#cancel { 
                background-color: #374151; 
                color: #9CA3AF;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(30, 30, 30, 30)
        
        title = QLabel("🔐 СИСТЕМА АВТОРИЗАЦИИ")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        subtitle = QLabel("Введите 15-значный ключ доступа к системе CAGI")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("•••••••••••••••")
        self.key_input.setMaxLength(15)
        self.key_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.key_input)
        
        self.counter_label = QLabel("0 / 15")
        self.counter_label.setStyleSheet("color: #6B7280; font-size: 11px;")
        self.counter_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.counter_label)
        
        self.key_input.textChanged.connect(self._update_counter)
        self.key_input.returnPressed.connect(self._on_submit)
        
        button_layout = QHBoxLayout()
        
        self.submit_btn = QPushButton("🔓 ПОДТВЕРДИТЬ")
        self.submit_btn.clicked.connect(self._on_submit)
        
        self.cancel_btn = QPushButton("✖ ВЫХОД")
        self.cancel_btn.setObjectName("cancel")
        self.cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(self.cancel_btn)
        button_layout.addWidget(self.submit_btn)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        self.attempts = 0
        self.max_attempts = 5
    
    def _update_counter(self, text):
        filtered = ''.join(c for c in text if c.isdigit())
        if filtered != text:
            self.key_input.setText(filtered)
        self.counter_label.setText(f"{len(filtered)} / 15")
        
        if len(filtered) == 15:
            self.counter_label.setStyleSheet("color: #00FFCC; font-size: 11px; font-weight: bold;")
        else:
            self.counter_label.setStyleSheet("color: #6B7280; font-size: 11px;")
    
    def _on_submit(self):
        key = self.key_input.text().strip()
        
        if len(key) != 15:
            QMessageBox.warning(self, "Ошибка", "Ключ должен содержать ровно 15 цифр!")
            return
        
        self.attempts += 1
        success, description = verify_key(key)
        
        if success:
            self.accepted_description = description
            self.accepted_key = key
            self.accept()
        else:
            remaining = self.max_attempts - self.attempts
            if remaining <= 0:
                QMessageBox.critical(self, "⛔ ДОСТУП ЗАБЛОКИРОВАН", 
                                   "Превышено количество попыток!\nПрограмма будет закрыта.")
                self.reject()
            else:
                QMessageBox.warning(self, "❌ Неверный ключ", 
                                  f"Неверный ключ доступа.\nОсталось попыток: {remaining}")
                self.key_input.clear()
                self.key_input.setFocus()
