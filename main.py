
import os
import re
import sqlite3
from urllib.parse import urlparse

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 7268792623
DB_NAME = "hosting.db"


# DATABASE
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            repo TEXT,
            status TEXT DEFAULT 'Pending'
        )
    """)

    conn.commit()
    conn.close()


# VALIDATE GITHUB URL
def valid_repo(url):
    try:
        parsed = urlparse(url.strip())

        if parsed.scheme != "https":
            return False

        if parsed.hostname != "github.com":
            return False

        parts = parsed.path.strip("/").split("/")

        if len(parts) != 2:
            return False

        return all(
            re.fullmatch(r"[A-Za-z0-9_.-]+", part)
            for part in parts
        )

    except Exception:
        return False


# START COMMAND
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid = user.id

    conn = sqlite3.connect(DB_NAME)
    conn.execute(
        "INSERT OR IGNORE INTO users VALUES (?)",
        (uid,)
    )
    conn.commit()
    conn.close()

    text = (
        "🤖 BOT HOSTING PLATFORM\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👋 Welcome {user.first_name}!\n\n"
        "🚀 Host your Telegram bots using GitHub.\n\n"
        "📌 Available Commands:\n"
        "/addrepo - Add GitHub repository\n"
        "/mybots - My hosted bots\n"
        "/help - Help menu\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🟢 Hosting Manager Online"
    )

    await update.message.reply_text(text)


# HELP COMMAND
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 HOSTING HELP\n\n"
        "/start - Start bot\n"
        "/addrepo URL - Add GitHub repository\n"
        "/mybots - View your repositories\n"
        "/removebot ID - Remove registration\n"
        "/help - Help menu"
    )


# ADD REPOSITORY
async def addrepo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if not context.args:
        await update.message.reply_text(
            "❌ Please provide a GitHub repository URL.\n\n"
            "Example:\n"
            "/addrepo https://github.com/username/repository"
        )
        return

    repo = context.args[0].strip()

    if not valid_repo(repo):
        await update.message.reply_text(
            "❌ Invalid GitHub repository URL.\n"
            "Please use:\n"
            "https://github.com/username/repository"
        )
        return

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute(
        "SELECT COUNT(*) FROM bots WHERE user_id=?",
        (uid,)
    )

    count = cur.fetchone()[0]

    if count >= 3:
        conn.close()
        await update.message.reply_text(
            "❌ Maximum 3 repository registrations allowed."
        )
        return

    cur.execute(
        "INSERT INTO bots (user_id, repo) VALUES (?, ?)",
        (uid, repo)
    )

    bot_id = cur.lastrowid

    conn.commit()
    conn.close()

    await update.message.reply_text(
        "✅ REPOSITORY REGISTERED!\n\n"
        f"🆔 Bot ID: {bot_id}\n"
        f"📂 Repository: {repo}\n"
        "📊 Status: Pending\n\n"
        "Your repository is registered.\n"
        "Execution will be enabled after secure runner setup."
    )


# MY BOTS
async def mybots(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute(
        "SELECT id, repo, status FROM bots WHERE user_id=?",
        (uid,)
    )

    rows = cur.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text(
            "📂 You have no registered repositories.\n\n"
            "Use /addrepo to add one."
        )
        return

    text = "📂 YOUR REPOSITORIES\n━━━━━━━━━━━━━━━━━━\n\n"

    for bot_id, repo, status in rows:
        text += (
            f"🆔 ID: {bot_id}\n"
            f"📂 {repo}\n"
            f"📊 Status: {status}\n\n"
        )

    await update.message.reply_text(text)


# REMOVE REPOSITORY
async def removebot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Usage: /removebot BOT_ID"
        )
        return

    bot_id = int(context.args[0])

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute(
        "DELETE FROM bots WHERE id=? AND user_id=?",
        (bot_id, uid)
    )

    deleted = cur.rowcount

    conn.commit()
    conn.close()

    if deleted:
        await update.message.reply_text(
            "✅ Repository registration removed."
        )
    else:
        await update.message.reply_text(
            "❌ Repository not found."
        )


# ADMIN STATISTICS
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Access denied.")
        return

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM bots")
    bots = cur.fetchone()[0]

    cur.execute(
        "SELECT COUNT(*) FROM bots WHERE status='Running'"
    )
    running = cur.fetchone()[0]

    conn.close()

    await update.message.reply_text(
        "👑 ADMIN STATISTICS\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 Total Users: {users}\n"
        f"🤖 Registered Repositories: {bots}\n"
        f"🟢 Running Bots: {running}"
    )


# MAIN
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is missing!")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("addrepo", addrepo))
    app.add_handler(CommandHandler("mybots", mybots))
    app.add_handler(CommandHandler("removebot", removebot))
    app.add_handler(CommandHandler("stats", stats))

    print("Hosting Manager Started!")

    app.run_polling()


if __name__ == "__main__":
    main()
