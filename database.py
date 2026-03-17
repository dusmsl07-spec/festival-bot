import sqlite3
import datetime
import os

def init_db():
    """Создает базу данных и таблицу заявок"""
    conn = sqlite3.connect('festival.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS applications
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  user_name TEXT,
                  full_name TEXT,
                  phone TEXT,
                  email TEXT,
                  photo_url TEXT,
                  photo_attachment TEXT,
                  status TEXT DEFAULT 'new',
                  admin_comment TEXT,
                  created_at TEXT)''')
    conn.commit()
    conn.close()
    print("✅ База данных создана")

def save_application(user_id, user_name, full_name, phone, email, photo_url, photo_attachment):
    """Сохраняет заявку в базу данных"""
    conn = sqlite3.connect('festival.db')
    c = conn.cursor()
    created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''INSERT INTO applications 
                 (user_id, user_name, full_name, phone, email, photo_url, photo_attachment, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (user_id, user_name, full_name, phone, email, photo_url, photo_attachment, created_at))
    conn.commit()
    conn.close()
    print(f"✅ Заявка от пользователя {user_id} сохранена")

def get_new_applications():
    """Получает все новые заявки"""
    conn = sqlite3.connect('festival.db')
    c = conn.cursor()
    c.execute("SELECT * FROM applications WHERE status='new' ORDER BY created_at DESC")
    result = c.fetchall()
    conn.close()
    return result

def update_application_status(user_id, status, comment=""):
    """Обновляет статус заявки"""
    conn = sqlite3.connect('festival.db')
    c = conn.cursor()
    c.execute("UPDATE applications SET status=?, admin_comment=? WHERE user_id=? AND status='new'",
              (status, comment, user_id))
    conn.commit()
    conn.close()
    print(f"✅ Статус заявки пользователя {user_id} обновлен на {status}")

def get_all_applications():
    """Получает все заявки (для администратора)"""
    conn = sqlite3.connect('festival.db')
    c = conn.cursor()
    c.execute("SELECT * FROM applications ORDER BY created_at DESC")
    result = c.fetchall()
    conn.close()
    return result