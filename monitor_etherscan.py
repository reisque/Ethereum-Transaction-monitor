#!/usr/bin/env python3

import requests
import time
import re
import json
import os
import traceback
from datetime import datetime
from bs4 import BeautifulSoup
from datetime import datetime, UTC

# ==============================
# CONFIG (SET YOUR KEYS HERE)
# ==============================

TELEGRAM_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID"

DISCORD_WEBHOOK_URL = "YOUR_DISCORD_WEBOOK"

URL = "https://etherscan.io/txs"
SEEN_DB = "seen_tx_hashes.json"

COIN_NAME = "Ethereum"
COIN_SYMBOL = "ETH"

# ==============================
# UI / LOG SYSTEM
# ==============================

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def log(msg, level="INFO"):
    now = datetime.now().strftime("%H:%M:%S")

    colors = {
        "INFO": "\033[94m",
        "SUCCESS": "\033[92m",
        "WARNING": "\033[93m",
        "ERROR": "\033[91m"
    }

    reset = "\033[0m"
    color = colors.get(level, "\033[94m")

    print(f"{color}[{now}] [{level}] {msg}{reset}")

# ==============================
# NOTIFICATIONS
# ==============================

def send_telegram(message):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        data = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        requests.post(url, data=data, timeout=10)
    except:
        log("Failed to send Telegram message", "ERROR")

def send_discord_embed(tx):
    try:
        url = f"https://etherscan.io/tx/{tx['hash']}"
        value = f"${tx['usd']:,.2f}" if tx["usd"] else tx["raw"]

        embed = {
            "embeds": [
                {
                    "title": "🚨 New Transaction Detected",
                    "color": 5763719,  # azul bonito
                    "fields": [
                        {
                            "name": "Crypto",
                            "value": f"{COIN_NAME} ({COIN_SYMBOL})",
                            "inline": True
                        },
                        {
                            "name": "Value",
                            "value": value,
                            "inline": True
                        },
                        {
                            "name": "Transaction",
                            "value": f"[View on Etherscan]({url})",
                            "inline": False
                        }
                    ],
                    "footer": {
                        "text": "Etherscan Monitor Pro"
                    },
                    "timestamp": datetime.now(UTC).isoformat()
                }
            ]
        }

        requests.post(DISCORD_WEBHOOK_URL, json=embed, timeout=10)

    except:
        log("Failed to send Discord embed", "ERROR")

# ==============================
# DATA HANDLING
# ==============================

def load_seen():
    if os.path.exists(SEEN_DB):
        try:
            with open(SEEN_DB, "r") as f:
                return set(json.load(f))
        except:
            return set()
    return set()

def save_seen(seen):
    try:
        with open(SEEN_DB, "w") as f:
            json.dump(list(seen), f)
    except:
        log("Error saving seen database", "ERROR")

def parse_usd(text):
    if not text:
        return None
    m = re.search(r"\$[\d,]+(?:\.\d+)?", text)
    if not m:
        return None
    try:
        return float(m.group(0).replace("$", "").replace(",", ""))
    except:
        return None

# ==============================
# SCRAPER
# ==============================

def fetch_transactions():
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(URL, headers=headers, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")

        txs = []

        for row in soup.select("table tbody tr"):
            cols = row.find_all("td")
            if len(cols) < 4:
                continue

            link = cols[1].find("a")
            if not link:
                continue

            tx_hash = link.text.strip()

            row_text = row.get_text(" ", strip=True)
            usd = parse_usd(row_text)

            txs.append({
                "hash": tx_hash,
                "usd": usd,
                "raw": cols[3].text.strip()
            })

        return txs

    except Exception as e:
        log(f"Error fetching transactions: {e}", "ERROR")
        return []

# ==============================
# TELEGRAM MESSAGE
# ==============================

def build_telegram_message(tx):
    url = f"https://etherscan.io/tx/{tx['hash']}"
    value = f"${tx['usd']:,.2f}" if tx["usd"] else tx["raw"]

    return (
        f"🚨 <b>New Transaction Detected</b>\n\n"
        f"Crypto: {COIN_NAME} ({COIN_SYMBOL})\n"
        f"Value: {value}\n\n"
        f"Hash: <a href=\"{url}\">{tx['hash']}</a>"
    )

# ==============================
# MAIN
# ==============================

def main():
    clear()
    print("==== ETHERSCAN MONITOR PRO ====\n")

    min_val = float(input("Enter MIN value (USD): "))
    max_val = float(input("Enter MAX value (USD): "))

    print("\nNotification mode:")
    print("1 - Telegram")
    print("2 - Discord")
    print("3 - Both")
    print("4 - None")

    choice = input("\nSelect: ")

    clear()
    log("Starting monitor...", "SUCCESS")

    seen = load_seen()

    while True:
        try:
            txs = fetch_transactions()
            txs.reverse()

            for tx in txs:
                if tx["hash"] in seen:
                    continue

                usd = tx["usd"]

                if usd is not None:
                    if usd <= min_val or usd > max_val:
                        log(f"Ignored {tx['hash']} (${usd})", "WARNING")
                        seen.add(tx["hash"])
                        continue

                telegram_msg = build_telegram_message(tx)

                if choice == "1":
                    send_telegram(telegram_msg)

                elif choice == "2":
                    send_discord_embed(tx)

                elif choice == "3":
                    send_telegram(telegram_msg)
                    send_discord_embed(tx)

                log(f"Matched: {tx['hash']} (${usd})", "SUCCESS")

                seen.add(tx["hash"])

            save_seen(seen)
            time.sleep(10)

        except Exception as e:
            log(f"Main loop error: {e}", "ERROR")
            traceback.print_exc()
            time.sleep(5)

# ==============================

if __name__ == "__main__":
    main()