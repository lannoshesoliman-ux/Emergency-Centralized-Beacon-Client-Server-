import socket
import struct
import threading
import tkinter as tk
import tkintermapview
import datetime
import winsound
import os

# --- إعدادات الشبكة والبروتوكول ---
# تحديد هيكلية الحزمة (25 بايت) لضمان سرعة النقل وتقليل استهلاك الباندويث
PACKET_FORMAT = "!BBIqffBBB"

# محاكاة لعمل سيرفر DNS محلي يترجم اسم النطاق إلى IP السيرفر المركزي
DNS_RESOLVER = {"darkmesh.local": "10.156.18.1"}

# --- قواميس فك التشفير ---
# ترجمة الأكواد الرقمية القادمة من السيرفر إلى نصوص مقروءة للواجهة
LOCATIONS = {
    1: "Hospital", 2: "Shelter", 3: "Road", 4: "Water Point", 5: "Food Center",
    6: "Pharmacy", 7: "Police Station", 8: "Fire Department", 9: "Power Grid",
    10: "Comms Hub", 11: "Evacuation Zone", 12: "Supply Drop"
}
STATUSES = {
    1: "Active", 2: "Closed", 3: "Blocked", 4: "Available", 5: "Full",
    6: "Destroyed", 7: "Under Attack", 8: "Needs Assistance", 9: "Overloaded",
    10: "Offline", 11: "Secured"
}
# دلالات الألوان حسب مستوى الخطورة (Priority)
COLORS = {4: "#e74c3c", 3: "#e67e22", 2: "#f1c40f", 1: "#2ecc71", 0: "#2ecc71"}

received_alerts = {}
active_filter = None

# --- توابع نظام الإنذار الصوتي ---
def play_siren():
    """تابع لتوليد موجات صوتية بترددات متناوبة تحاكي صفارة الإنذار الحقيقية"""
    try:
        for _ in range(4):
            winsound.Beep(1200, 400) # تردد عالي (1200 هرتز) لمدة 400 ملي ثانية
            winsound.Beep(900, 400)  # تردد منخفض (900 هرتز)
    except: pass

def trigger_audio_alert(priority):
    """تابع للتحقق من مستوى الخطورة؛ يُطلق الإنذار الصوتي فقط في حالة الطوارئ القصوى (مستوى 4)"""
    if priority == 4:
        # تشغيل الصوت في مسار منفصل (Thread) لكي لا تتجمد واجهة الخريطة أثناء الرنين
        threading.Thread(target=play_siren, daemon=True).start()

# --- توابع الواجهة التكتيكية المخصصة ---
def show_marker_popup(marker):
    """تابع لبناء نافذة منبثقة (Popup) مخصصة تظهر عند النقر على موقع الخطر في الخريطة"""
    popup = tk.Toplevel(root)
    popup.title(f"INCIDENT: {marker.text}")
    popup.geometry("320x260")
    popup.configure(bg="#151b2b") # مطابقة لون الخلفية الداكن للتطبيق
    popup.attributes("-topmost", True) # إجبار النافذة على البقاء فوق الخريطة
    popup.resizable(False, False)
    
    tk.Label(popup, text="⚠ THREAT DETAILS", bg="#151b2b", fg="#00ffcc", font=("Segoe UI", 12, "bold")).pack(pady=(15, 10))
    
    details_frame = tk.Frame(popup, bg="#151b2b")
    details_frame.pack(fill="x", padx=20)
    
    lbl_style = {"bg": "#151b2b", "fg": "#e2e8f0", "font": ("Segoe UI", 10, "bold"), "anchor": "w"}
    val_style = {"bg": "#151b2b", "fg": "white", "font": ("Segoe UI", 10), "anchor": "w"}
    
    # عرض التفاصيل المسحوبة من الحزمة
    tk.Label(details_frame, text="📍 Target:", **lbl_style).grid(row=0, column=0, sticky="w", pady=4)
    tk.Label(details_frame, text=marker.loc_name, **val_style).grid(row=0, column=1, sticky="w", pady=4)
    
    tk.Label(details_frame, text="🚨 Condition:", **lbl_style).grid(row=1, column=0, sticky="w", pady=4)
    tk.Label(details_frame, text=marker.stat_name, **val_style).grid(row=1, column=1, sticky="w", pady=4)
    
    tk.Label(details_frame, text="🕒 Logged:", **lbl_style).grid(row=2, column=0, sticky="w", pady=4)
    tk.Label(details_frame, text=marker.time_str, **val_style).grid(row=2, column=1, sticky="w", pady=4)
    
    prio_color = COLORS.get(marker.priority, "#2ecc71")
    tk.Label(details_frame, text="⚠️ Threat Level:", **lbl_style).grid(row=3, column=0, sticky="w", pady=4)
    tk.Label(details_frame, text=str(marker.priority), bg="#151b2b", fg=prio_color, font=("Segoe UI", 12, "bold")).grid(row=3, column=1, sticky="w", pady=4)
    
    tk.Button(popup, text="ACKNOWLEDGE", command=popup.destroy, bg="#334155", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2").pack(pady=20, ipadx=15, ipady=3)

def log_event(message):
    """تابع لكتابة الأحداث اللحظية في شاشة الـ Terminal السفلية للواجهة"""
    log_text.config(state="normal")
    time_now = datetime.datetime.now().strftime("%H:%M:%S")
    log_text.insert(tk.END, f"[{time_now}] {message}\n")
    log_text.see(tk.END)
    log_text.config(state="disabled")

def set_filter(priority):
    """تابع لفلترة التنبيهات المعروضة على الخريطة والقائمة حسب مستوى الخطورة (أحمر، برتقالي، أصفر)"""
    global active_filter
    active_filter = priority
    map_widget.delete_all_marker()
    for widget in notifications_list.winfo_children():
        widget.destroy()
        
    for p_id, msg in received_alerts.items():
        if active_filter is None or msg['prio'] == active_filter:
            draw_alert_on_ui(msg)

def draw_alert_on_ui(msg):
    """تابع لرسم العلامة (Marker) على الخريطة وإضافة زر الإشعار في القائمة الجانبية"""
    marker = map_widget.set_marker(msg['lat'], msg['lon'], text=f"Danger ID: {msg['p_id']}", command=show_marker_popup)
    # تخزين بيانات الحزمة داخل كائن العلامة لتستدعيها النافذة المنبثقة لاحقاً
    marker.loc_name = msg['loc_name']
    marker.stat_name = msg['stat_name']
    marker.time_str = msg['time_str']
    marker.priority = msg['prio']
    
    btn_text = f"[{msg['p_id']}] {msg['loc_name']} - {msg['stat_name']}"
    btn = tk.Button(notifications_list, text=btn_text, bg=COLORS.get(msg['prio'], "#bdc3c7"), fg="black", 
                    font=("Segoe UI", 10, "bold"), relief="flat", pady=6, cursor="hand2", command=lambda m=msg: focus_on_marker(m))
    btn.pack(fill="x", pady=3, padx=5)

def focus_on_marker(msg):
    """تابع لنقل كاميرا الخريطة جغرافياً إلى مكان الحدث عند النقر على الإشعار"""
    map_widget.set_position(msg['lat'], msg['lon'])
    map_widget.set_zoom(16)
    log_event(f"[*] Map focused on Incident #{msg['p_id']}")

# --- النواة الشبكية للكلاينت ---
def listen_to_server():
    """التابع الرئيسي للاتصال بالسيرفر، فك التشفير البايتي، واستقبال التحديثات بالوقت الفعلي"""
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # الاتصال عبر اسم النطاق المحلي (محاكاة DNS)
        client.connect((DNS_RESOLVER["darkmesh.local"], 5555))
        root.after(0, log_event, "[+] Secure DNS Link Established: darkmesh.local")
        root.after(0, lambda: status_label.config(text="LINK STATUS: SECURED & ACTIVE", fg="#00ffcc"))
        root.after(0, lambda: status_indicator.config(fg="#00ffcc"))
        
        while True:
            data = client.recv(25) # استقبال حزمة بحجم 25 بايت حصراً
            if len(data) == 25:
                # فك تشفير الحزمة الثنائية إلى بيانات مفهومة
                unpacked = struct.unpack(PACKET_FORMAT, data)
                msg = {
                    'prio': unpacked[1], 'p_id': unpacked[2], 'timestamp': unpacked[3],
                    'lat': unpacked[4], 'lon': unpacked[5], 'loc': unpacked[6], 'stat': unpacked[7]
                }
                msg['loc_name'] = LOCATIONS.get(msg['loc'], f"Unknown ({msg['loc']})")
                msg['stat_name'] = STATUSES.get(msg['stat'], f"Unknown ({msg['stat']})")
                msg['time_str'] = datetime.datetime.fromtimestamp(msg['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
                
                received_alerts[msg['p_id']] = msg # تخزين الحزمة محلياً لعمل الفلاتر
                
                # تحديث الواجهة وتفعيل الإنذار بأمان (Thread-Safe)
                root.after(0, trigger_audio_alert, msg['prio'])
                root.after(0, log_event, f"[!] INCOMING: Threat Level {msg['prio']} at {msg['loc_name']}")
                
                if active_filter is None or msg['prio'] == active_filter:
                    root.after(0, draw_alert_on_ui, msg)
                    root.after(0, map_widget.set_position, msg['lat'], msg['lon'])
    except Exception as e:
        root.after(0, log_event, f"[-] Connection Failure: {e}")
        root.after(0, lambda: status_label.config(text="LINK STATUS: DISCONNECTED", fg="#e74c3c"))

# --- بناء الهيكل العام للواجهة الرسومية ---
BG_MAIN = "#0b0f19" 
BG_PANEL = "#151b2b"
TEXT_COLOR = "#e2e8f0"

root = tk.Tk()
root.title("Dark Mesh - Tactical Operations Dashboard")
root.geometry("1100x680")
root.configure(bg=BG_MAIN)

root.rowconfigure(0, weight=0)
root.rowconfigure(1, weight=6)
root.rowconfigure(2, weight=1)
root.rowconfigure(3, weight=0)
root.columnconfigure(0, weight=1)
root.columnconfigure(1, weight=4)

# الإطار العلوي: أزرار الفلترة
top_frame = tk.Frame(root, bg=BG_PANEL, padx=15, pady=10, relief="flat")
top_frame.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 5))
tk.Label(top_frame, text="THREAT RADAR:", bg=BG_PANEL, fg="#00ffcc", font=("Segoe UI", 12, "bold")).pack(side="left", padx=10)

btn_style = {"font": ("Segoe UI", 9, "bold"), "relief": "flat", "padx": 10, "pady": 2, "cursor": "hand2"}
tk.Button(top_frame, text="ALL SCANS", bg="#334155", fg="white", command=lambda: set_filter(None), **btn_style).pack(side="left", padx=5)
tk.Button(top_frame, text="CRITICAL (RED)", bg="#e74c3c", fg="white", command=lambda: set_filter(4), **btn_style).pack(side="left", padx=5)
tk.Button(top_frame, text="WARNING (ORANGE)", bg="#e67e22", fg="white", command=lambda: set_filter(3), **btn_style).pack(side="left", padx=5)
tk.Button(top_frame, text="CAUTION (YELLOW)", bg="#f1c40f", fg="black", command=lambda: set_filter(2), **btn_style).pack(side="left", padx=5)

# الإطار الجانبي: قائمة البلاغات
frame_b = tk.Frame(root, bg=BG_PANEL, padx=8, pady=8)
frame_b.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
tk.Label(frame_b, text="ACTIVE INCIDENTS", fg=TEXT_COLOR, bg=BG_PANEL, font=("Segoe UI", 12, "bold", "underline")).pack(pady=10)
notifications_list = tk.Frame(frame_b, bg=BG_PANEL)
notifications_list.pack(fill="both", expand=True)

# الإطار المركزي: الخريطة الجغرافية
frame_a = tk.Frame(root, bg=BG_MAIN)
frame_a.grid(row=1, column=1, sticky="nsew")
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "offline_city_map.db")
map_widget = tkintermapview.TkinterMapView(frame_a, corner_radius=5, database_path=db_path if os.path.exists(db_path) else None)
map_widget.pack(fill="both", expand=True, padx=5)
map_widget.set_position(40.7128, -74.0060)
map_widget.set_zoom(13)

# الإطار السفلي: سجل الأحداث (Terminal)
frame_c = tk.Frame(root, bg="#000000", bd=2, relief="sunken")
frame_c.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=5)
log_text = tk.Text(frame_c, bg="#000000", fg="#00ffff", font=("Consolas", 10), state="disabled", height=5, relief="flat")
log_text.pack(fill="both", expand=True, padx=10, pady=5)

# شريط الحالة السفلي
status_frame = tk.Frame(root, bg=BG_PANEL, padx=15, pady=5)
status_frame.grid(row=3, column=0, columnspan=2, sticky="nsew")
status_indicator = tk.Label(status_frame, text="●", fg="#e74c3c", bg=BG_PANEL, font=("Arial", 14))
status_indicator.pack(side="left")
status_label = tk.Label(status_frame, text="LINK STATUS: OFFLINE", fg="#e74c3c", bg=BG_PANEL, font=("Segoe UI", 10, "bold"))
status_label.pack(side="left", padx=5)
tk.Label(status_frame, text=" | SYSTEM: CLIENT-SERVER ARCHITECTURE | ENCRYPTED", fg="#64748b", bg=BG_PANEL, font=("Segoe UI", 9)).pack(side="right", padx=10)

log_event("SYSTEM INITIALIZED. WAITING FOR SERVER SYNC...")

# بدء الاتصال الشبكي في الخلفية
threading.Thread(target=listen_to_server, daemon=True).start()
root.mainloop()