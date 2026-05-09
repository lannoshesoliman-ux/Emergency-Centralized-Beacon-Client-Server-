import socket
import struct
import time

# --- إعدادات الاتصال ---
SERVER_IP = "192.168.104.1" 
SERVER_PORT = 5555
PACKET_FORMAT = "!BBIqffBBB" # q صغير لضمان التوافق

def create_packet():
    magic_byte = 0x5A
    priority = 3
    packet_id = 1002
    timestamp = int(time.time())
    lat = 33.5104
    lon = 36.2783
    loc_key = 1
    stat_key = 2

    header_format = "!BBIqffBB"
    header = struct.pack(header_format, magic_byte, priority, packet_id, timestamp, lat, lon, loc_key, stat_key)
    checksum = sum(header) % 256
    return header + struct.pack("B", checksum)

def run_client():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        print(f"[*] Connecting to {SERVER_IP}:{SERVER_PORT}...")
        client.connect((SERVER_IP, SERVER_PORT))
        
        packet = create_packet()
        client.send(packet)
        print("[+] Data sent successfully!")

        # انتظار الرد (تمت زيادة وقت الانتظار قليلاً)
        response = client.recv(1024)
        if response:
            print(f"[SERVER SAYS]: {response.decode()}")
        else:
            print("[!] Server closed connection without response.")

    except Exception as e:
        print(f"[!] Error: {e}")
    finally:
        client.close()
        print("[*] Connection closed.")

if __name__ == "__main__":
    run_client()