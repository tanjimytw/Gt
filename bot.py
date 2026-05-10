import telebot
from telebot import types
import sqlite3
from datetime import date

# --- CONFIGURATION ---
API_TOKEN = '8619212784:AAGNRWitsKF5EScwGnTvhUMAzatrGjj2Glo'
ADMIN_ID = 8061525743
bot = telebot.TeleBot(API_TOKEN)

# --- DATABASE SETUP ---
def get_db_connection():
    conn = sqlite3.connect('bot_data.db', check_same_thread=False)
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (id INTEGER PRIMARY KEY, lang TEXT, balance REAL DEFAULT 0)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS tasks 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, username TEXT, 
                       password TEXT, tfa TEXT, date TEXT, status TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --- START & TERMS ---
@bot.message_handler(commands=['start'])
def start(message):
    terms = """📜 *Terms of Service & Privacy Policy*\n\nBy using this bot, you agree to our rules. [Your full terms here...]"""
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🇧🇩 বাংলা", callback_data="lang_bn"),
               types.InlineKeyboardButton("🇺🇸 English", callback_data="lang_en"))
    markup.add(types.InlineKeyboardButton("🇮🇳 Hindi", callback_data="lang_hi"),
               types.InlineKeyboardButton("🇸🇦 Arabic", callback_data="lang_ar"))
    
    bot.send_message(message.chat.id, terms, parse_mode="Markdown")
    bot.send_message(message.chat.id, "Select your language / আপনার ভাষা নির্বাচন করুন:", reply_markup=markup)

# --- CALLBACKS ---
@bot.callback_query_handler(func=lambda call: call.data.startswith('lang_'))
def set_language(call):
    lang = call.data.split('_')[1]
    user_id = call.from_user.id
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO users (id, lang, balance) VALUES (?, ?, (SELECT balance FROM users WHERE id=?))", 
                   (user_id, lang, user_id))
    conn.commit()
    conn.close()
    
    bot.answer_callback_query(call.id, "Language set!")
    main_menu(call.message, lang)

def main_menu(message, lang):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    if lang == 'bn':
        markup.add("📝 রিপোর্ট জমা দিন", "🏆 লিডারবোর্ড")
        markup.add("💰 প্রোফাইল", "💸 উইথড্র", "🛠 সাপোর্ট")
        text = "স্বাগতম! মেনু থেকে একটি অপশন বেছে নিন:"
    else:
        markup.add("📝 Submit Report", "🏆 Leaderboard")
        markup.add("💰 Profile", "💸 Withdraw", "🛠 Support")
        text = "Welcome! Select an option from the menu:"
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# --- ADMIN PANEL ---
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id == ADMIN_ID:
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("📊 Live Stats", "🌍 World Data")
        markup.add("🚀 Bulk Action", "📢 Broadcast")
        bot.send_message(message.chat.id, "👑 Tanjim Admin Panel", reply_markup=markup)

# --- SUBMIT WORK ---
@bot.message_handler(func=lambda m: m.text in ["📝 Submit Report", "📝 রিপোর্ট জমা দিন"])
def submit_request(message):
    msg = bot.send_message(message.chat.id, "Send in format: `User:Pass:2FA`", parse_mode="Markdown")
    bot.register_next_step_handler(msg, process_submission)

def process_submission(message):
    try:
        data = message.text.split(':')
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO tasks (user_id, username, password, tfa, date, status) VALUES (?, ?, ?, ?, ?, ?)",
                       (message.from_user.id, data[0], data[1], data[2], str(date.today()), 'Pending'))
        conn.commit()
        conn.close()
        bot.reply_to(message, "✅ Submitted successfully!")
    except:
        bot.reply_to(message, "❌ Format Error! Try again.")

# --- WORLD DATA (ADMIN) ---
@bot.message_handler(func=lambda m: m.text == "🌍 World Data" and m.from_user.id == ADMIN_ID)
def show_world_data(message):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username, password, tfa FROM tasks WHERE status='Pending'")
    rows = cursor.fetchall()
    conn.close()
    
    if rows:
        report = "📦 *Pending Data:*\n\n"
        for row in rows:
            report += f"`{row[0]}:{row[1]}:{row[2]}`\n"
        bot.send_message(message.chat.id, report, parse_mode="Markdown")
    else:
        bot.send_message(message.chat.id, "No data found.")

# --- BULK ACTION ---
@bot.message_handler(func=lambda m: m.text == "🚀 Bulk Action" and m.from_user.id == ADMIN_ID)
def bulk_action_menu(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Approve", callback_data="bulk_A"),
               types.InlineKeyboardButton("❌ Reject", callback_data="bulk_R"))
    bot.send_message(message.chat.id, "Choose action for bulk list:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('bulk_'))
def handle_bulk(call):
    action = call.data.split('_')[1]
    msg = bot.send_message(call.message.chat.id, "Paste the list of Usernames:")
    bot.register_next_step_handler(msg, lambda m: run_bulk(m, action))

def run_bulk(message, action):
    usernames = message.text.split('\n')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    for uname in usernames:
        uname = uname.strip()
        cursor.execute("SELECT user_id FROM tasks WHERE username=? AND status='Pending'", (uname,))
        row = cursor.fetchone()
        if row:
            u_id = row[0]
            if action == 'A':
                cursor.execute("UPDATE users SET balance = balance + 0.03 WHERE id=?", (u_id,))
                cursor.execute("UPDATE tasks SET status='Approved' WHERE username=?", (uname,))
                bot.send_message(u_id, f"✅ Report approved, +$0.03\n✉ Comment: .")
            else:
                cursor.execute("UPDATE tasks SET status='Rejected' WHERE username=?", (uname,))
                bot.send_message(u_id, f"❌ Report rejected. Reason: Account blocked: `{uname}`", parse_mode="Markdown")
    
    conn.commit()
    conn.close()
    bot.send_message(message.chat.id, "✅ Bulk processing done!")

bot.infinity_polling()
      
