import struct # المكتبة المسؤولة عن تحويل البيانات لبايتات (Binary)
import time   # لجلب الوقت الحالي (Timestamp)

# 1. تعريف "قاموس البيانات" لتقليل الحجم
# بدلاً من إرسال كلمة "Hospital"، نرسل الرقم 1 فقط (يوفر مساحة هائلة)
LOCATIONS = {
    "National_Hospital": 1,
    "Fire_Station": 2,
    "Public_Shelter": 3
}

STATUS = {
    "Earthquake": 1,
    "Flood": 2,
    "Internet_Outage": 3
}

# 2. تعريف هيكل الحزمة (25 بايت) بناءً على الوثيقة
# ! : Network Order (لضمان أن السيرفر يفهم الترتيب بشكل صحيح)
# B : 1 Byte, I: 4 Bytes, L: 8 Bytes, f: 4 Bytes
# الإجمالي: 1+1+4+8+4+4+1+1+1 = 25 Byte
PACKET_FORMAT = "!BBILffBBB" 

def create_packet(packet_id, lat, lon, loc_name, stat_name):
    """دالة بناء الحزمة - مهمة زينة الأساسية"""
    
    magic_byte = 0x5A  # هوية النظام (Magic Byte) من الوثيقة
    priority = 3      # أعلى مستوى أهمية للطوارئ
    timestamp = int(time.time()) # توقيت Unix (8 بايت)
    
    # تحويل الأسماء إلى أرقام من القاموس
    loc_key = LOCATIONS.get(loc_name, 0)
    stat_key = STATUS.get(stat_name, 0)
    
    # بناء الحزمة بدون الـ Checksum أولاً (24 بايت)
    temp_format = "!BBIQffBB"
    header = struct.pack(temp_format, magic_byte, priority, packet_id, timestamp, lat, lon, loc_key, stat_key)
    
    # حساب بايت التحقق (Checksum) لضمان سلامة البيانات
    # ببساطة نجمع كل البايتات ونأخذ باقي القسمة على 256
    checksum = sum(header) % 256
    
    # الحزمة النهائية الكاملة (25 با"""  """يت)
    full_packet = header + struct.pack("B", checksum)
    return full_packet

# تجربة بسيطة للتأكد من الحجم
if __name__ == "__main__":
    test_packet = create_packet(101, 33.5104, 36.2783, "National_Hospital", "Earthquake")
    print(f"Packet created successfully!")
    print(f"Total Size: {len(test_packet)} Bytes") # يجب أن يطبع 25