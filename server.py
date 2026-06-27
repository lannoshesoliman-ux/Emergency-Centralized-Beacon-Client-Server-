import socket
import struct
import time
import sqlite_db  # هنا التصحيح: استدعاء ملفك الخاص sqlite_db.py
# this is server code
def start_server():
    SERVER_IP = "0.0.0.0"
    SERVER_PORT = 5555
    format_string = "!BBIqffBBB" 

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((SERVER_IP, SERVER_PORT))
    server_socket.listen(1)
    print(f"[*] Server listening on port {SERVER_PORT}...")

    try:
        client_sock, address = server_socket.accept()
        print(f"[+] Connection established from {address}")

        data = client_sock.recv(25)
        if len(data) == 25:
            unpacked = struct.unpack(format_string, data)
            print(f"[+] Received Packet ID: {unpacked[2]}")

            # النداء الصحيح للدالة من ملفك
            sqlite_db.save_alert(unpacked[2], unpacked[3], unpacked[4], unpacked[5], unpacked[6], unpacked[7])
            print("[*] Data saved to database successfully.")

            client_sock.send(b"ACK - Signal Received and Logged")
            time.sleep(1) 
        else:
            print(f"[!] Invalid packet size: {len(data)} bytes.")
    
    except Exception as e:
        print(f"[!] An error occurred: {e}")
        
    finally:
        if 'client_sock' in locals(): client_sock.close()
        server_socket.close()
        print("[*] Server stopped.")

if __name__ == "__main__":
    start_server()