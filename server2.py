import socket
import struct
import threading
import time
import sqlite3
import os
import tkinter as tk
from tkinter import ttk

# تحديد المسار المطلق لحفظ قاعدة البيانات في جهاز أدمن السيرفر (رهف)
DB_PATH = r"C:\Users\ASUS\OneDrive\سطح المكتب\project\server.py"
PACKET_FORMAT = "!BBIqffBBB" # تنسيق التغليف البايتي الثابت
clients_list = [] # قائمة لتتبع الكلاينت المتصلين حالياً
DNS_TABLE = {"darkmesh.local": "0.0.0.0"} # السيرفر يستمع على جميع الواجهات

# القواميس الموحدة
LOC_KEYS = ["1 - Hospital", "2 - Shelter", "3 - Road", "4 - Water Point", "5 - Food Center", "6 - Pharmacy", "7 - Police Station", "8 - Fire Department", "9 - Power Grid", "10 - Comms Hub", "11 - Evacuation Zone", "12 - Supply Drop"]
STAT_KEYS = ["1 - Active", "2 - Closed", "3 - Blocked", "4 - Available", "5 - Full", "6 - Destroyed", "7 - Under Attack", "8 - Needs Assistance", "9 - Overloaded", "10 - Offline", "11 - Secured"]

# --- توابع إدارة قاعدة البيانات (SQLite) ---
def init_db():
    """إنشاء ملف قاعدة البيانات وجدول التنبيهات إذا لم يكن موجوداً"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, priority INTEGER, timestamp INTEGER, lat REAL, lon REAL, loc_key INTEGER, stat_key INTEGER)''')
    conn.commit()
    conn.close()

def save_alert_to_db(priority, timestamp, lat, lon, loc_key, stat_key):
    """حفظ الحزمة المنشأة في الداتا بيس وإرجاع الـ ID التسلسلي الخاص بها"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO alerts (priority, timestamp, lat, lon, loc_key, stat_key) VALUES (?, ?, ?, ?, ?, ?)''', (priority, timestamp, lat, lon, loc_key, stat_key))
    conn.commit()
    last_id = cursor.lastrowid # جلب الـ ID الذي تم توليده تلقائياً
    conn.close()
    return last_id

# --- النواة الشبكية للسيرفر ---
def broadcast_alert(loc_key, stat_key, priority, lat, lon):
    """تابع لتغليف البيانات (Packing) وبثها لجميع الأجهزة المتصلة دفعة واحدة"""
    magic_byte = 0x5A # بايت للتحقق من أمان الحزمة
    timestamp = int(time.time())
    
    # حفظ في قاعدة البيانات أولاً
    packet_id = save_alert_to_db(priority, timestamp, lat, lon, loc_key, stat_key)
    
    # تغليف البيانات إلى Binary
    header_format = "!BBIqffBB"
    header = struct.pack(header_format, magic_byte, priority, packet_id, timestamp, lat, lon, loc_key, stat_key)
    checksum = sum(header) % 256 # حساب المجموع الاختباري للتحقق من سلامة الحزمة
    full_packet = header + struct.pack("B", checksum)
    
    # حلقة إرسال الحزمة لكل جهاز متصل (Broadcasting)
    for client_sock in clients_list[:]:
        try: client_sock.sendall(full_packet)
        except: clients_list.remove(client_sock) # إزالة الكلاينت إذا كان قد فصل من الشبكة
    print(f"[+] Deployed Packet ID {packet_id}")

def handle_client(client_sock, address):
    """تابع يعمل كـ Thread مستقل لكل كلاينت؛ يستقبل الطلبات ويدير محرك المزامنة (Delta-Sync)"""
    clients_list.append(client_sock)
    while True:
        try:
            data = client_sock.recv(1024)
            if not data: break
            try:
                # محرك الـ Delta-Sync: إذا أرسل الكلاينت آخر ID لديه، السيرفر يرسل المفقود فقط
                last_client_id = int(data.decode().strip())
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT id, priority, timestamp, lat, lon, loc_key, stat_key FROM alerts WHERE id > ?", (last_client_id,))
                missing_alerts = cursor.fetchall()
                conn.close()
                
                # إعادة ضخ البيانات المفقودة للكلاينت
                for alert in missing_alerts:
                    magic_byte = 0x5A
                    header = struct.pack("!BBIqffBB", magic_byte, alert[1], alert[0], alert[2], alert[3], alert[4], alert[5], alert[6])
                    checksum = sum(header) % 256
                    full_packet = header + struct.pack("B", checksum)
                    client_sock.sendall(full_packet)
                    time.sleep(0.1) # منع تداخل الحزم
            except ValueError: pass
        except: break
    clients_list.remove(client_sock)
    client_sock.close()

def start_networking():
    """تهيئة المقبس (Socket) والبدء بالاستماع للاتصالات الواردة"""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((DNS_TABLE["darkmesh.local"], 5555))
    server.listen(5)
    while True:
        client_sock, addr = server.accept()
        # فتح مسار جديد لكل كلاينت يدخل للشبكة
        threading.Thread(target=handle_client, args=(client_sock, addr), daemon=True).start()

def send_from_ui():
    """قراءة المدخلات من واجهة السيرفر وتمريرها لتابع البث"""
    loc = int(loc_var.get().split(" - ")[0])
    stat = int(stat_var.get().split(" - ")[0])
    prio = int(prio_var.get())
    latitude = float(lat_entry.get())
    longitude = float(lon_entry.get())
    broadcast_alert(loc, stat, prio, latitude, longitude)

# --- بناء الواجهة الرسومية الخاصة بالسيرفر المركزي ---
BG_MAIN = "#0b0f19"
BG_PANEL = "#151b2b"

init_db() # التأكد من جاهزية قاعدة البيانات عند الإقلاع
root = tk.Tk()
root.title("Dark Mesh - Main Server Console")
root.geometry("420x520")
root.configure(bg=BG_MAIN)

tk.Label(root, text="SERVER COMMAND CENTER", bg=BG_MAIN, fg="#00ffcc", font=("Segoe UI", 14, "bold")).pack(pady=15)

lbl_style = {"bg": BG_MAIN, "fg": "#e2e8f0", "font": ("Segoe UI", 10)}

tk.Label(root, text="Target Facility:", **lbl_style).pack(pady=2)
loc_var = tk.StringVar(value=LOC_KEYS[0])
ttk.Combobox(root, textvariable=loc_var, values=LOC_KEYS, state="readonly", width=35).pack()

tk.Label(root, text="Condition Status:", **lbl_style).pack(pady=2)
stat_var = tk.StringVar(value=STAT_KEYS[6])
ttk.Combobox(root, textvariable=stat_var, values=STAT_KEYS, state="readonly", width=35).pack()

tk.Label(root, text="Threat Level (0-4):", **lbl_style).pack(pady=2)
prio_var = tk.StringVar(value="4")
ttk.Combobox(root, textvariable=prio_var, values=["0", "1", "2", "3", "4"], state="readonly", width=35).pack()

tk.Label(root, text="GPS Latitude:", **lbl_style).pack(pady=2)
lat_entry = tk.Entry(root, width=38, bg=BG_PANEL, fg="white", insertbackground="white", relief="flat")
lat_entry.insert(0, "40.7128")
lat_entry.pack(ipady=3)

tk.Label(root, text="GPS Longitude:", **lbl_style).pack(pady=2)
lon_entry = tk.Entry(root, width=38, bg=BG_PANEL, fg="white", insertbackground="white", relief="flat")
lon_entry.insert(0, "-74.0060")
lon_entry.pack(ipady=3)

tk.Button(root, text="DEPLOY CRITICAL ALERT", command=send_from_ui, bg="#e74c3c", fg="white", font=("Segoe UI", 11, "bold"), relief="flat", width=25, pady=8, cursor="hand2").pack(pady=30)

# بدء استماع السيرفر في الخلفية عند تشغيل التطبيق
threading.Thread(target=start_networking, daemon=True).start()
root.mainloop()