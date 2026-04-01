from tkinter import *
from tkinter.ttk import Progressbar
from tkinter import ttk
from tkinter import messagebox
import pyttsx3
import time
import sqlite3
import threading

# DATABASE
current_user = ""
conn = sqlite3.connect("charging.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    time_taken INTEGER,
    limit_value INTEGER,
    final_battery INTEGER
)
""")
conn.commit()

# 🔊 SINGLE ENGINE (FIXED ERROR)
engine = pyttsx3.init()

# VOICE FLAGS
voice_running = False
half_spoken = False
almost_spoken = False
full_spoken = False

def speak_once(text):
    try:
        engine.say(text)
        engine.runAndWait()
        time.sleep(0.5)
    except:
        pass

def speak_loop():
    global voice_running
    while voice_running:
        try:
            temp_engine = pyttsx3.init()
            temp_engine.say("Battery is fully charged. Please unplug the charger.")
            temp_engine.runAndWait()
            time.sleep(2)
        except:
            pass

# GLOBAL
charger_connected = True
dark_mode = False

# LOGIN
def login():
    global current_user

    username = user.get().strip()

    if username == "":
        error.set("❌ Please enter username")
    else:
        current_user = username
        login_window.destroy()
        open_main()

login_window = Tk()
login_window.title("Login")
login_window.geometry("250x150")

user = StringVar()
error = StringVar()

Label(login_window, text="Enter Your Name").pack()
Entry(login_window, textvariable=user).pack()
Label(login_window, textvariable=error, fg="red").pack()

Button(login_window, text="Start", command=login).pack(pady=10)

# MAIN
def open_main():
    global root, battery, running, time_elapsed, locked, mode_var
    global percent, status, entry, progress, temp_text, time_text, lock_text, health_text, start_btn

    battery = 0
    running = False
    time_elapsed = 0
    locked = False

    root = Tk()
    root.title("Smart Overcharge Protection")
    root.geometry("400x550")

    percent = StringVar(value="0%")
    status = StringVar()
    temp_text = StringVar()
    time_text = StringVar(value="Time: 0 sec")
    lock_text = StringVar()
    health_text = StringVar()

    Label(root, text="Enter Limit (1-100):").pack()
    entry = Entry(root)
    entry.pack()

    Label(root, textvariable=percent, font=("Arial", 25)).pack(pady=10)

    progress = Progressbar(root, length=300, maximum=100)
    progress.pack(pady=10)

    Label(root, textvariable=status).pack()
    Label(root, textvariable=temp_text).pack()
    Label(root, textvariable=time_text).pack()
    Label(root, textvariable=health_text).pack()
    Label(root, textvariable=lock_text, fg="red").pack()

    mode_var = StringVar(value="Normal")
    Label(root, text="Charging Mode").pack()
    OptionMenu(root, mode_var, "Fast", "Normal", "Eco").pack()

    start_btn = Button(root, text="Start Charging", command=start)
    start_btn.pack(pady=5)

    Button(root, text="Stop Charging", command=stop_charging).pack(pady=5)
    Button(root, text="Toggle Charger", command=toggle_charger).pack(pady=5)
    Button(root, text="Dark Mode", command=toggle_dark_mode).pack(pady=5)
    Button(root, text="View History", command=show_history).pack(pady=5)

    root.mainloop()

# FUNCTIONS
def toggle_charger():
    global charger_connected, running, voice_running
    charger_connected = not charger_connected

    if not charger_connected:
        running = False
        voice_running = False
        status.set("🔌 Charger Disconnected")
    else:
        status.set("🔌 Charger Connected")

def toggle_dark_mode():
    global dark_mode
    dark_mode = not dark_mode
    root.configure(bg="black" if dark_mode else "white")

def stop_charging():
    global running, voice_running
    running = False
    voice_running = False
    status.set("⛔ Charging Stopped")

# CORE LOGIC
def update_battery(limit):
    global battery, running, time_elapsed, locked, voice_running, charger_connected
    global half_spoken, almost_spoken, full_spoken

    if not running:
        return

    # DISCHARGING
    if not charger_connected:
        if battery > 0:
            battery -= 1
            percent.set(f"{battery}%")
            progress['value'] = battery
            status.set("🔋 Discharging...")
            root.after(1000, update_battery, limit)
        return

    percent.set(f"{battery}%")
    progress['value'] = battery

    # TEMPERATURE
    if battery < 80:
        temperature = round(25 + battery * 0.2, 1)
    else:
        temperature = round(30 + (battery - 80) * 0.8, 1)

    temp_text.set(f"Temperature: {temperature} °C")

    # OVERHEAT
    if battery >= 80 and temperature > 45:
        status.set("🔥 Overheat! Charging Stopped")
        running = False
        voice_running = False
        return

    # TIMER
    time_elapsed += 1
    time_text.set(f"Time: {time_elapsed} sec")

    # HEALTH
    if battery < 50:
        health_text.set("Health: Good")
    elif battery < 80:
        health_text.set("Health: Normal")
    else:
        health_text.set("Health: Poor")

    # 🔊 EXACT HALF ALERT
    if battery >= limit // 2 and not half_spoken:
        half_spoken = True
        speak_once(f"Battery reached {limit // 2} percent")

    # 🔊 EXACT 5% BEFORE
    if battery >= limit - 5 and not almost_spoken:
        print("DEBUG: Almost full triggered", battery)
        almost_spoken = True
        speak_once("Battery almost full")

    # 🔊 FULL CHARGE
    if battery >= limit-1 and not full_spoken:
        full_spoken = True

        charger_connected = False
        voice_running = True
        threading.Thread(target=speak_loop, daemon=True).start()

        status.set("✅ Fully Charged - Auto Cut-Off")

        cursor.execute(
            "INSERT INTO history (username, time_taken, limit_value, final_battery) VALUES (?, ?, ?, ?)",
            (current_user, time_elapsed, limit, battery)
        )
        conn.commit()

        locked = True
        lock_text.set("🔒 System Locked")
        start_btn.config(state=DISABLED)

        running = False
        return

    # SPEED CONTROL (1% ONLY)
    mode = mode_var.get()
    if mode == "Fast":
        delay = 400
    elif mode == "Eco":
        delay = 1200
    else:
        delay = 800

    battery += 1   # ✅ ALWAYS 1%

    root.after(delay, update_battery, limit)

def start():
    global battery, running, time_elapsed, locked, voice_running
    global half_spoken, almost_spoken, full_spoken

    if locked:
        return

    voice_running = False
    half_spoken = False
    almost_spoken = False
    full_spoken = False

    battery = 0
    time_elapsed = 0
    running = True

    try:
        limit = int(entry.get())
        if limit > 100 or limit <= 0:
            status.set("❌ Enter 1–100")
            return
    except:
        status.set("❌ Invalid input")
        return

    update_battery(limit)

# HISTORY
def show_history():
    history_window = Toplevel()
    history_window.title("Charging History")

    cursor.execute("SELECT username, time_taken, limit_value, final_battery FROM history")
    rows = cursor.fetchall()

    for row in rows:
        Label(history_window, text=f"{row[0]} | {row[1]} sec | {row[2]}% | {row[3]}%").pack()

login_window.mainloop()