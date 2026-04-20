import socket
import threading
import json

# ============================================================
# SERVER CONFIGURATION
# ------------------------------------------------------------
# Defines the IP address and port where the server will run.
# All clients must connect using this same address and port.
# ============================================================
HOST = '127.0.0.1'
PORT = 1234

# ============================================================
# CLIENT STORAGE & THREAD SAFETY
# ------------------------------------------------------------
# 'clients' dictionary stores all connected users:
#   username -> client socket
#
# 'lock' ensures thread-safe access when multiple clients
# connect/disconnect or send messages simultaneously.
# ============================================================
clients = {}
lock = threading.Lock()

# ============================================================
# FILE SIZE LIMIT
# ------------------------------------------------------------
# Sets the maximum allowed file size (10 MB) for file transfers.
# Any file exceeding this limit will be rejected.
# ============================================================
MAX_FILE_BYTES = 10 * 1024 * 1024


def broadcast_user_list():
    # ========================================================
    # BROADCAST ONLINE USERS
    # --------------------------------------------------------
    # Sends the updated list of currently connected users
    # to all clients. This keeps each client's sidebar updated.
    # ========================================================
    with lock:
        names = list(clients.keys())
        msg = json.dumps({"type": "user_list", "users": names}) + "\n"
        data = msg.encode()
        for sock in clients.values():
            try:
                sock.sendall(data)
            except Exception:
                pass


def send_to(username, payload: dict):
    # ========================================================
    # SEND MESSAGE TO SPECIFIC USER
    # --------------------------------------------------------
    # Sends a JSON message (payload) to a single user
    # identified by their username.
    # ========================================================
    with lock:
        sock = clients.get(username)
    if sock:
        try:
            sock.sendall((json.dumps(payload) + "\n").encode())
        except Exception:
            pass


def route(payload: dict, sender: str):
    # ========================================================
    # MESSAGE ROUTING LOGIC
    # --------------------------------------------------------
    # Decides how messages are delivered:
    # - If "to" exists → private message
    # - If no "to" → broadcast to all users
    #
    # Also attaches sender info to the message.
    # ========================================================
    to = payload.get("to")
    payload["from"] = sender

    if to:
        # Private message → send to receiver and sender
        send_to(to, payload)
        send_to(sender, payload)
    else:
        # Broadcast → send to all except sender
        with lock:
            targets = [u for u in clients if u != sender]
        for u in targets:
            send_to(u, payload)
        send_to(sender, payload)


def handle_client(client_socket, addr):
    # ========================================================
    # CLIENT HANDLER
    # --------------------------------------------------------
    # Handles communication for a single connected client.
    # Responsibilities:
    # - Register username
    # - Receive messages continuously
    # - Process text and file messages
    # - Handle client disconnection
    # ========================================================
    username = None
    buffer = ""
    try:
        # ====================================================
        # USER REGISTRATION
        # ----------------------------------------------------
        # First message from client must be a "register" request
        # containing the username.
        # ====================================================
        raw = client_socket.recv(4096).decode()
        data = json.loads(raw.strip())

        if data.get("type") != "register":
            client_socket.close()
            return

        username = data["username"].strip()

        # Store user in dictionary
        with lock:
            clients[username] = client_socket

        print(f"[+] {username} connected from {addr}")
        broadcast_user_list()

        # ====================================================
        # MESSAGE RECEIVING LOOP
        # ----------------------------------------------------
        # Continuously listens for incoming data from client.
        # Uses a buffer to handle multiple messages properly.
        # ====================================================
        while True:
            chunk = client_socket.recv(65536).decode("utf-8", errors="replace")
            if not chunk:
                break
            buffer += chunk

            # Split messages using newline delimiter
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue

                msg_type = data.get("type")

                # ====================================================
                # TEXT MESSAGE HANDLING
                # ----------------------------------------------------
                # Routes normal chat messages to intended users.
                # ====================================================
                if msg_type == "message":
                    route(data, username)

                # ====================================================
                # FILE MESSAGE HANDLING
                # ----------------------------------------------------
                # Checks file size before sending.
                # If too large → send error back to sender.
                # ====================================================
                elif msg_type == "file":
                    if data.get("size", 0) <= MAX_FILE_BYTES:
                        route(data, username)
                    else:
                        send_to(username, {
                            "type": "error",
                            "text": "File too large"
                        })

    finally:
        # ====================================================
        # CLIENT DISCONNECTION HANDLING
        # ----------------------------------------------------
        # Removes user from active list and updates all clients.
        # ====================================================
        if username:
            with lock:
                clients.pop(username, None)
            print(f"[-] {username} disconnected")
            broadcast_user_list()
        client_socket.close()


def main():
    # ========================================================
    # SERVER INITIALIZATION
    # --------------------------------------------------------
    # Creates the server socket, binds it to host/port,
    # and starts listening for incoming client connections.
    # ========================================================
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(10)

    print("Server running...")

    # ========================================================
    # CLIENT CONNECTION LOOP
    # --------------------------------------------------------
    # Accepts new clients continuously and assigns each
    # client to a separate thread for handling.
    # ========================================================
    while True:
        client_socket, addr = server.accept()
        threading.Thread(target=handle_client,
                         args=(client_socket, addr), daemon=True).start()


# ============================================================
# ENTRY POINT
# ------------------------------------------------------------
# Starts the server when the script is executed.
# ============================================================
if __name__ == "__main__":
    main()