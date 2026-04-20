# ============================================================
# Client.py Overview
# ------------------------------------------------------------
# This file represents the client-side application of a 
# real-time chat system built using Python.
#
# The client connects to a central server using TCP sockets
# and allows multiple users to communicate with each other
# through a graphical user interface (GUI) created using Tkinter.
#
# Key Features:
# - User Authentication:
#   Prompts the user to enter a username before connecting
#   to the server.
#
# - Real-Time Messaging:
#   Users can send and receive text messages instantly.
#   Messages are displayed in chat bubbles with timestamps.
#
# - File Sharing:
#   Supports sending and receiving files (up to a defined size limit)
#   using Base64 encoding. Users can download and open received files.
#
# - Contact Management:
#   Displays a dynamic list of online users in a sidebar.
#   Users can select a contact to start a private conversation.
#
# - Chat History:
#   Maintains message history for each user during the session
#   and re-renders it when switching between chats.
#
# - Graphical User Interface:
#   Includes:
#     • Sidebar (online users)
#     • Top bar (active chat info)
#     • Chat display area (messages/files)
#     • Input bar (text + file sending)
#
# - Threading:
#   Uses a background thread to continuously receive data
#   from the server without freezing the UI.
#
# - Event Handling:
#   Handles user actions such as sending messages, selecting
#   contacts, uploading files, and closing the application.
#
# Overall, this file manages all client-side operations,
# including network communication, UI rendering, and user
# interactions in the chat system.
# ============================================================

import socket
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox, filedialog
from datetime import datetime
import json
import base64
import os
import subprocess
import sys

# Server address and port (must match server.py)
# ================= NETWORK CONFIG =================
# Defines where the client connects (server IP + port)
HOST = '127.0.0.1'
PORT = 1234

# ================= UI COLOR SYSTEM =================
# All colors used in the UI (dark theme)
# Helps keep design consistent across the app
BG_DARK        = "#1a1a2e"
BG_SIDEBAR     = "#0f172a"
BG_TOPBAR      = "#16213e"
BG_OTHER       = "#1e293b"
BG_SELF        = "#4f46e5"
BG_INPUT       = "#1e293b"
BG_ACTIVE      = "#1e293b"
BG_FILE_SELF   = "#3730a3"
BG_FILE_OTHER  = "#0f2744"
COLOR_SELF_TXT = "#e0e7ff"
COLOR_OTHER_TXT= "#cbd5e1"
COLOR_SEND     = "#4f46e5"
COLOR_STATUS   = "#22c55e"
COLOR_SUBTEXT  = "#64748b"
COLOR_TOPBAR_T = "#e2e8f0"
PLACEHOLDER    = "Type a message..."

# ================= FILE SETTINGS =================
# Controls limits and rules for file sharing
MAX_FILE_MB = 10

# ================= USER AVATAR SETTINGS =================
# Each user gets a random color pair based on username
# This makes users visually distinguishable
AVATAR_COLORS = [
    ("#1e3a5f", "#93c5fd"),
    ("#3b1f6e", "#c4b5fd"),
    ("#1f3a2a", "#6ee7b7"),
    ("#3a1f1f", "#fca5a5"),
    ("#3a2f1f", "#fcd34d"),
    ("#1f3040", "#67e8f9"),
]

# ================= FILE ICON MAPPING =================
# Maps file extensions to emojis for display in chat
FILE_ICONS = {
    ".pdf":  "📄", ".doc": "📝", ".docx": "📝",
    ".xls":  "📊", ".xlsx": "📊", ".ppt": "📋", ".pptx": "📋",
    ".zip":  "🗜", ".rar": "🗜", ".7z": "🗜",
    ".mp3":  "🎵", ".wav": "🎵", ".mp4": "🎬", ".avi": "🎬",
    ".jpg":  "🖼", ".jpeg": "🖼", ".png": "🖼", ".gif": "🖼",
    ".py":   "🐍", ".js": "📜", ".html": "🌐", ".css": "🎨",
    ".txt":  "📃",
}

def get_file_icon(filename):
    # Return the right icon for the file type
    ext = os.path.splitext(filename)[1].lower()
    return FILE_ICONS.get(ext, "📁")

def get_avatar_colors(name):
    # Pick a consistent color pair for a user based on their name
    return AVATAR_COLORS[abs(hash(name)) % len(AVATAR_COLORS)]

def get_initials(name):
    # Get 2-letter initials from the username (e.g. "Ali Khan" -> "AK")
    parts = name.strip().split()
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) >= 2 else name[:2].upper()

def human_size(nbytes):
    # Convert bytes to a readable size like "2 KB" or "1 MB"
    for unit in ("B", "KB", "MB"):
        if nbytes < 1024:
            return f"{nbytes:.0f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} GB"


# Ask the user to enter their username before opening the chat window
_tmp = tk.Tk()
_tmp.withdraw()
username = simpledialog.askstring("Username", "Enter your username:", parent=_tmp)
_tmp.destroy()

if not username or not username.strip():
    messagebox.showerror("Error", "Username cannot be empty.")
    exit()
username = username.strip()

# Connect to the server
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    client.connect((HOST, PORT))
except Exception as e:
    messagebox.showerror("Connection Error", f"Could not connect:\n{e}")
    exit()

# Send our username to the server to register
client.sendall((json.dumps({"type": "register", "username": username}) + "\n").encode())

# Track which chat is currently open and store message history per user
current_chat = None
chat_history = {}

# Create the main app window
window = tk.Tk()
window.title(f"Chat — {username}")
window.geometry("720x640")
window.configure(bg=BG_DARK)
window.resizable(True, True)

# Split the window into a left sidebar and a right main area
sidebar = tk.Frame(window, bg=BG_SIDEBAR, width=210)
sidebar.pack(side=tk.LEFT, fill=tk.Y)
sidebar.pack_propagate(False)

main_area = tk.Frame(window, bg=BG_DARK)
main_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

# Sidebar header showing the logged-in user's name and avatar
sb_header = tk.Frame(sidebar, bg=BG_TOPBAR, height=60)
sb_header.pack(fill=tk.X)
sb_header.pack_propagate(False)

own_av_bg, own_av_fg = get_avatar_colors(username)
sb_av = tk.Canvas(sb_header, width=36, height=36, bg=BG_TOPBAR, highlightthickness=0)
sb_av.pack(side=tk.LEFT, padx=(10, 6), pady=12)
sb_av.create_oval(2, 2, 34, 34, fill=own_av_bg, outline="")
sb_av.create_text(18, 18, text=get_initials(username),
                  fill=own_av_fg, font=("Helvetica", 10, "bold"))

tk.Label(sb_header, text=username, bg=BG_TOPBAR,
         fg=COLOR_TOPBAR_T, font=("Helvetica", 11, "bold")).pack(side=tk.LEFT)

tk.Frame(sidebar, bg="#1e293b", height=1).pack(fill=tk.X)
tk.Label(sidebar, text="CONTACTS", bg=BG_SIDEBAR,
         fg=COLOR_SUBTEXT, font=("Helvetica", 8, "bold"),
         pady=8).pack(anchor="w", padx=12)

# Scrollable list of online contacts in the sidebar
contact_canvas = tk.Canvas(sidebar, bg=BG_SIDEBAR, highlightthickness=0)
contact_canvas.pack(fill=tk.BOTH, expand=True)
contact_frame = tk.Frame(contact_canvas, bg=BG_SIDEBAR)
contact_canvas.create_window((0, 0), window=contact_frame, anchor="nw")
contact_frame.bind("<Configure>",
    lambda e: contact_canvas.configure(scrollregion=contact_canvas.bbox("all")))

# Stores the sidebar row widget for each contact
contact_widgets = {}

def draw_contact(name):
    # Add a new contact row to the sidebar when a user comes online
    if name == username or name in contact_widgets:
        return

    row = tk.Frame(contact_frame, bg=BG_SIDEBAR, cursor="hand2", pady=2)
    row.pack(fill=tk.X, padx=6, pady=2)

    av_bg, av_fg = get_avatar_colors(name)
    av = tk.Canvas(row, width=34, height=34, bg=BG_SIDEBAR, highlightthickness=0)
    av.pack(side=tk.LEFT, padx=(4, 8))
    av.create_oval(2, 2, 32, 32, fill=av_bg, outline="")
    av.create_text(17, 17, text=get_initials(name),
                   fill=av_fg, font=("Helvetica", 9, "bold"))

    info = tk.Frame(row, bg=BG_SIDEBAR)
    info.pack(side=tk.LEFT, fill=tk.X, expand=True)
    name_lbl = tk.Label(info, text=name, bg=BG_SIDEBAR,
                        fg=COLOR_TOPBAR_T, font=("Helvetica", 10, "bold"), anchor="w")
    name_lbl.pack(fill=tk.X)
    st_lbl = tk.Label(info, text="● online", bg=BG_SIDEBAR,
                      fg=COLOR_STATUS, font=("Helvetica", 8), anchor="w")
    st_lbl.pack(fill=tk.X)

    # Clicking anywhere on the row opens the chat with that person
    for w in (row, av, info, name_lbl, st_lbl):
        w.bind("<Button-1>", lambda e, n=name: open_chat(n))

    contact_widgets[name] = row


def remove_contact(name):
    # Remove a contact from the sidebar when they go offline
    if name in contact_widgets:
        contact_widgets[name].destroy()
        del contact_widgets[name]
    if current_chat == name:
        _show_empty("Contact has disconnected.")


def highlight_contact(name):
    # Highlight the active contact in the sidebar
    for n, w in contact_widgets.items():
        bg = BG_ACTIVE if n == name else BG_SIDEBAR
        try:
            w.configure(bg=bg)
            for c in w.winfo_children():
                c.configure(bg=bg)
                for gc in c.winfo_children():
                    try:
                        gc.configure(bg=bg)
                    except Exception:
                        pass
        except Exception:
            pass


# Top bar showing the name and avatar of the person you are chatting with
topbar = tk.Frame(main_area, bg=BG_TOPBAR, height=60)
topbar.pack(fill=tk.X)
topbar.pack_propagate(False)

topbar_av = tk.Canvas(topbar, width=40, height=40, bg=BG_TOPBAR, highlightthickness=0)
topbar_av.pack(side=tk.LEFT, padx=(12, 8), pady=10)
topbar_av.create_oval(2, 2, 38, 38, fill="#334155", outline="")
topbar_av.create_text(20, 20, text="?", fill="#64748b", font=("Helvetica", 12, "bold"))

tb_info = tk.Frame(topbar, bg=BG_TOPBAR)
tb_info.pack(side=tk.LEFT, fill=tk.Y, pady=10)

topbar_name = tk.Label(tb_info, text="Select a contact", bg=BG_TOPBAR,
                       fg=COLOR_TOPBAR_T, font=("Helvetica", 13, "bold"))
topbar_name.pack(anchor="w")

tb_sr = tk.Frame(tb_info, bg=BG_TOPBAR)
tb_sr.pack(anchor="w")
tb_dot = tk.Canvas(tb_sr, width=8, height=8, bg=BG_TOPBAR, highlightthickness=0)
tb_dot.pack(side=tk.LEFT, pady=2)
tb_dot.create_oval(1, 1, 7, 7, fill=COLOR_STATUS, outline="")
tk.Label(tb_sr, text="online", bg=BG_TOPBAR,
         fg=COLOR_STATUS, font=("Helvetica", 10)).pack(side=tk.LEFT, padx=3)

tk.Label(topbar, text=f"You: {username}", bg=BG_TOPBAR,
         fg=COLOR_SUBTEXT, font=("Helvetica", 10)).pack(side=tk.RIGHT, padx=12)

tk.Frame(main_area, bg="#0f172a", height=1).pack(fill=tk.X)

def update_topbar(name):
    # Update the top bar avatar and name when a new chat is opened
    av_bg, av_fg = get_avatar_colors(name)
    topbar_av.delete("all")
    topbar_av.create_oval(2, 2, 38, 38, fill=av_bg, outline="")
    topbar_av.create_text(20, 20, text=get_initials(name),
                          fill=av_fg, font=("Helvetica", 11, "bold"))
    topbar_name.config(text=name)


# Scrollable chat message area
chat_outer = tk.Frame(main_area, bg=BG_DARK)
chat_outer.pack(fill=tk.BOTH, expand=True)

chat_canvas = tk.Canvas(chat_outer, bg=BG_DARK, highlightthickness=0)
chat_scroll = tk.Scrollbar(chat_outer, orient="vertical", command=chat_canvas.yview)
scrollable_frame = tk.Frame(chat_canvas, bg=BG_DARK)

scrollable_frame.bind("<Configure>",
    lambda e: chat_canvas.configure(scrollregion=chat_canvas.bbox("all")))

chat_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
chat_canvas.configure(yscrollcommand=chat_scroll.set)
chat_canvas.pack(side="left", fill=tk.BOTH, expand=True)
chat_scroll.pack(side="right", fill=tk.Y)
chat_canvas.bind_all("<MouseWheel>",
    lambda e: chat_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

def _clear_chat():
    # Remove all message widgets from the chat area
    for w in scrollable_frame.winfo_children():
        w.destroy()

def _show_empty(msg="Select a contact to start chatting"):
    # Show a placeholder message when no chat is open
    _clear_chat()
    tk.Label(scrollable_frame, text=msg, bg=BG_DARK,
             fg=COLOR_SUBTEXT, font=("Helvetica", 11)).pack(expand=True, pady=80)

_show_empty()

def _add_date_badge():
    # Show today's date at the top of the chat
    row = tk.Frame(scrollable_frame, bg=BG_DARK)
    row.pack(fill=tk.X, pady=(10, 4))
    tk.Label(row, text=f"  {datetime.now().strftime('%A, %d %B')}  ",
             bg="#0f172a", fg=COLOR_SUBTEXT, font=("Helvetica", 9), pady=3).pack()

def _scroll_bottom():
    # Scroll the chat area down to show the latest message
    window.update_idletasks()
    chat_canvas.yview_moveto(1.0)


def render_text_bubble(parent, sender, text, timestamp, is_self):
    # Draw a text message bubble, aligned right for self and left for others
    bg_col = BG_SELF if is_self else BG_OTHER
    fg_col = COLOR_SELF_TXT if is_self else COLOR_OTHER_TXT
    anchor = "e" if is_self else "w"
    name_color = "#a5b4fc" if is_self else "#7dd3fc"
    time_color = "#6366f1" if is_self else COLOR_SUBTEXT

    row = tk.Frame(parent, bg=BG_DARK)
    row.pack(fill=tk.X, padx=8, pady=3)
    inner = tk.Frame(row, bg=BG_DARK)
    inner.pack(anchor=anchor)

    av_bg, av_fg = get_avatar_colors(sender)
    mini_av = tk.Canvas(inner, width=30, height=30, bg=BG_DARK, highlightthickness=0)
    mini_av.create_oval(2, 2, 28, 28, fill=av_bg, outline="")
    mini_av.create_text(15, 15, text=get_initials(sender),
                        fill=av_fg, font=("Helvetica", 8, "bold"))

    bubble = tk.Frame(inner, bg=bg_col, padx=10, pady=6)

    if is_self:
        mini_av.pack(side=tk.RIGHT, padx=(4, 0), anchor="s")
        bubble.pack(side=tk.RIGHT)
    else:
        mini_av.pack(side=tk.LEFT, padx=(0, 4), anchor="s")
        bubble.pack(side=tk.LEFT)

    tk.Label(bubble, text=sender, bg=bg_col, fg=name_color,
             font=("Helvetica", 9, "bold")).pack(anchor="w")
    tk.Label(bubble, text=text, bg=bg_col, fg=fg_col,
             font=("Helvetica", 11), wraplength=240, justify="left").pack(anchor="w")
    tk.Label(bubble, text=timestamp, bg=bg_col, fg=time_color,
             font=("Helvetica", 8)).pack(anchor="e")


def render_file_bubble(parent, sender, filename, filesize, b64data, timestamp, is_self):
    # Draw a file bubble showing the file name, size, icon, and a download button
    bg_col = BG_FILE_SELF if is_self else BG_FILE_OTHER
    anchor = "e" if is_self else "w"
    name_color = "#a5b4fc" if is_self else "#7dd3fc"
    time_color = "#6366f1" if is_self else COLOR_SUBTEXT
    icon = get_file_icon(filename)

    row = tk.Frame(parent, bg=BG_DARK)
    row.pack(fill=tk.X, padx=8, pady=3)
    inner = tk.Frame(row, bg=BG_DARK)
    inner.pack(anchor=anchor)

    av_bg, av_fg = get_avatar_colors(sender)
    mini_av = tk.Canvas(inner, width=30, height=30, bg=BG_DARK, highlightthickness=0)
    mini_av.create_oval(2, 2, 28, 28, fill=av_bg, outline="")
    mini_av.create_text(15, 15, text=get_initials(sender),
                        fill=av_fg, font=("Helvetica", 8, "bold"))

    bubble = tk.Frame(inner, bg=bg_col, padx=12, pady=8)

    if is_self:
        mini_av.pack(side=tk.RIGHT, padx=(4, 0), anchor="s")
        bubble.pack(side=tk.RIGHT)
    else:
        mini_av.pack(side=tk.LEFT, padx=(0, 4), anchor="s")
        bubble.pack(side=tk.LEFT)

    tk.Label(bubble, text=sender, bg=bg_col, fg=name_color,
             font=("Helvetica", 9, "bold")).pack(anchor="w")

    # File card showing the icon, name, and size
    file_card = tk.Frame(bubble, bg="#1e1b4b", padx=8, pady=6)
    file_card.pack(fill=tk.X, pady=(4, 6))

    tk.Label(file_card, text=icon, bg="#1e1b4b",
             font=("Helvetica", 20)).pack(side=tk.LEFT, padx=(0, 8))

    file_info = tk.Frame(file_card, bg="#1e1b4b")
    file_info.pack(side=tk.LEFT, fill=tk.X, expand=True)

    # Shorten the filename if it is too long to display
    display_name = filename if len(filename) <= 28 else filename[:25] + "..."
    tk.Label(file_info, text=display_name, bg="#1e1b4b",
             fg="#e0e7ff", font=("Helvetica", 10, "bold"),
             wraplength=180, justify="left").pack(anchor="w")
    tk.Label(file_info, text=human_size(filesize), bg="#1e1b4b",
             fg="#818cf8", font=("Helvetica", 9)).pack(anchor="w")

    def save_file(fn=filename, data=b64data):
        # Open a save dialog and write the decoded file to disk
        save_path = filedialog.asksaveasfilename(initialfile=fn, title="Save file as")
        if save_path:
            try:
                raw = base64.b64decode(data)
                with open(save_path, "wb") as f:
                    f.write(raw)
                if messagebox.askyesno("Saved", f"File saved!\nOpen it now?"):
                    _open_file(save_path)
            except Exception as e:
                messagebox.showerror("Save Error", str(e))

    tk.Button(bubble, text="⬇  Download", command=save_file,
              bg="#4f46e5", fg="white", relief="flat",
              font=("Helvetica", 9, "bold"),
              padx=10, pady=4, cursor="hand2",
              activebackground="#4338ca", activeforeground="white",
              bd=0).pack(anchor="w", pady=(0, 2))

    tk.Label(bubble, text=timestamp, bg=bg_col, fg=time_color,
             font=("Helvetica", 8)).pack(anchor="e")


def _open_file(path):
    # Open a saved file using the default app on Windows, Mac, or Linux
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception:
        pass


def redraw_chat(other):
    # Clear and re-render all messages for the selected contact
    _clear_chat()
    history = chat_history.get(other, [])
    if not history:
        return
    _add_date_badge()
    for item in history:
        _render_history_item(item)
    _scroll_bottom()


def _render_history_item(item):
    # Render a single message or file bubble from history
    is_self = item["sender"] == username
    if item["kind"] == "text":
        render_text_bubble(scrollable_frame, item["sender"],
                           item["text"], item["ts"], is_self)
    elif item["kind"] == "file":
        render_file_bubble(scrollable_frame, item["sender"],
                           item["filename"], item["size"],
                           item["data"], item["ts"], is_self)


def open_chat(other):
    # Open a private chat with the selected contact
    global current_chat
    current_chat = other
    update_topbar(other)
    highlight_contact(other)
    redraw_chat(other)
    msg_entry.config(state="normal")
    _entry_show_placeholder()
    msg_entry.focus()


def _store_and_render(item, other_party):
    # Save a message to history and show it immediately if the chat is open
    if other_party not in chat_history:
        chat_history[other_party] = []
    chat_history[other_party].append(item)

    if current_chat == other_party:
        if not scrollable_frame.winfo_children():
            _add_date_badge()
        _render_history_item(item)
        _scroll_bottom()


# Input bar at the bottom of the chat
tk.Frame(main_area, bg="#0f172a", height=1).pack(fill=tk.X)

input_bar = tk.Frame(main_area, bg=BG_TOPBAR)
input_bar.pack(fill=tk.X, ipady=6)

def pick_and_send_file():
    # Let the user pick a file and send it to the current contact
    if not current_chat:
        messagebox.showinfo("No chat", "Select a contact first.")
        return

    filepath = filedialog.askopenfilename(title="Choose a file to send")
    if not filepath:
        return

    filesize = os.path.getsize(filepath)
    if filesize > MAX_FILE_MB * 1024 * 1024:
        messagebox.showerror("Too large", f"File exceeds {MAX_FILE_MB} MB limit.")
        return

    filename = os.path.basename(filepath)
    with open(filepath, "rb") as f:
        b64data = base64.b64encode(f.read()).decode()

    payload = {
        "type":     "file",
        "to":       current_chat,
        "filename": filename,
        "size":     filesize,
        "data":     b64data,
    }
    try:
        client.sendall((json.dumps(payload) + "\n").encode())
    except Exception as e:
        messagebox.showerror("Send Error", str(e))

# Attach button (📎) to send files
tk.Button(input_bar, text="📎", command=pick_and_send_file,
          bg=BG_TOPBAR, fg="#94a3b8", relief="flat",
          font=("Helvetica", 16), cursor="hand2", bd=0,
          activebackground=BG_TOPBAR).pack(side=tk.LEFT, padx=(10, 2))

tk.Label(input_bar, text="☺", bg=BG_TOPBAR, fg=COLOR_SUBTEXT,
         font=("Helvetica", 16)).pack(side=tk.LEFT, padx=(2, 4))

entry_frame = tk.Frame(input_bar, bg=BG_INPUT,
                       highlightbackground="#334155", highlightthickness=1)
entry_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, pady=8)

# Text entry box (disabled until a contact is selected)
msg_entry = tk.Entry(entry_frame, bg=BG_INPUT, fg=COLOR_SUBTEXT,
                     insertbackground="white", relief="flat",
                     font=("Helvetica", 11), highlightthickness=0,
                     state="disabled")
msg_entry.pack(fill=tk.X, expand=True, padx=10, pady=7)

# Track whether the placeholder text is currently showing
_placeholder_active = True

def _entry_show_placeholder():
    # Show the grey hint text inside the input box
    global _placeholder_active
    _placeholder_active = True
    msg_entry.delete(0, tk.END)
    msg_entry.insert(0, PLACEHOLDER)
    msg_entry.config(fg=COLOR_SUBTEXT)

def _entry_clear_placeholder(event=None):
    # Clear the hint text when the user clicks the input box
    global _placeholder_active
    if _placeholder_active:
        _placeholder_active = False
        msg_entry.delete(0, tk.END)
        msg_entry.config(fg="#e2e8f0")

def _entry_restore_placeholder(event=None):
    # Restore the hint text if the user leaves the box empty
    if msg_entry.get().strip() == "":
        _entry_show_placeholder()

msg_entry.bind("<FocusIn>",  _entry_clear_placeholder)
msg_entry.bind("<FocusOut>", _entry_restore_placeholder)

def send_message(event=None):
    # Read the input box and send the message to the current contact
    if not current_chat or _placeholder_active:
        return
    text = msg_entry.get().strip()
    if not text:
        return
    payload = {"type": "message", "to": current_chat, "text": text}
    try:
        client.sendall((json.dumps(payload) + "\n").encode())
        _entry_show_placeholder()
    except Exception as e:
        messagebox.showerror("Send Error", str(e))

msg_entry.bind("<Return>", send_message)

# Send button (arrow icon)
send_c = tk.Canvas(input_bar, width=36, height=36, bg=BG_TOPBAR,
                   highlightthickness=0, cursor="hand2")
send_c.pack(side=tk.RIGHT, padx=(0, 10))
send_c.create_oval(2, 2, 34, 34, fill=COLOR_SEND, outline="")
send_c.create_polygon(11, 18, 26, 12, 26, 24, fill="white")
send_c.bind("<Button-1>", send_message)


def handle_incoming(data):
    # Process messages received from the server
    msg_type = data.get("type")

    if msg_type == "user_list":
        # Update the contacts sidebar with the current online users
        users = data.get("users", [])
        for u in users:
            if u != username:
                draw_contact(u)
        gone = [u for u in list(contact_widgets.keys()) if u not in users]
        for u in gone:
            remove_contact(u)

    elif msg_type == "message":
        # Store and display an incoming text message
        frm = data["from"]
        to = data.get("to")
        text = data["text"]
        other = to if frm == username else frm
        ts = datetime.now().strftime("%I:%M %p")
        _store_and_render({"kind": "text", "sender": frm,
                           "text": text, "ts": ts}, other)

    elif msg_type == "file":
        # Store and display an incoming file bubble
        frm = data["from"]
        to = data.get("to")
        filename = data["filename"]
        filesize = data["size"]
        b64data = data["data"]
        other = to if frm == username else frm
        ts = datetime.now().strftime("%I:%M %p")
        _store_and_render({"kind": "file", "sender": frm,
                           "filename": filename, "size": filesize,
                           "data": b64data, "ts": ts}, other)

    elif msg_type == "error":
        # Show any error message sent by the server
        messagebox.showerror("Server Error", data.get("text", "Unknown error"))


def receive_loop():
    # Continuously receive data from the server in a background thread
    buffer = ""
    while True:
        try:
            chunk = client.recv(65536).decode("utf-8", errors="replace")
            if not chunk:
                break
            buffer += chunk
            # Split incoming data by newline and process each message
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    window.after(0, handle_incoming, data)
                except json.JSONDecodeError:
                    continue
        except Exception:
            break

# Start the background thread that listens for incoming messages
threading.Thread(target=receive_loop, daemon=True).start()

def on_close():
    # Close the socket and exit the app cleanly when the window is closed
    try:
        client.close()
    except Exception:
        pass
    window.destroy()

window.protocol("WM_DELETE_WINDOW", on_close)
window.mainloop()