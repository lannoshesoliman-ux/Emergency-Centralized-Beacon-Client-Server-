import sqlite3

def save_alert(p_id, timestamp, lat, lon, loc_key, stat_key):
    # الاتصال بقاعدة البيانات (سيتم إنشاؤها تلقائياً باسم emergency.db)
    conn = sqlite3.connect('emergency.db')
    cursor = conn.cursor()

    # إنشاء الجدول في حال لم يكن موجوداً
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY,
            timestamp INTEGER,
            latitude REAL,
            longitude REAL,
            location_type INTEGER,
            status_type INTEGER
        )
    ''')

    # إدخال البيانات (استخدام REPLACE لتجنب أخطاء تكرار الـ ID)
    cursor.execute('''
        INSERT OR REPLACE INTO alerts (id, timestamp, latitude, longitude, location_type, status_type)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (p_id, timestamp, lat, lon, loc_key, stat_key))

    conn.commit()
    conn.close()
    print(f"--- Database Log: Packet {p_id} stored safely ---")
    