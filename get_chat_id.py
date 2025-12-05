import requests

# Your bot token
BOT_TOKEN = "8575455240:AAG4XMkpjGC0sWWe-fmirFM3LGUOPF9c5a4"

# Telegram API URL to get updates
url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"

response = requests.get(url).json()

# Check if there are messages
if response["ok"] and response["result"]:
    for update in response["result"]:
        chat_id = update["message"]["chat"]["id"]
        print("Your chat ID is:", chat_id)
else:
    print("No messages found. Send a message to your bot first!")

