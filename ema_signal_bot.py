import os
import time
from dotenv import load_dotenv
import ccxt
import pandas as pd
import requests
from datetime import datetime, timedelta

# Load .env variables
load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Exchange settings
EXCHANGE_ID = "binance"
SYMBOL = "BTC/USDT"
TIMEFRAME = "1m"
FAST_EMA = 9
SLOW_EMA = 21
POLL_SECONDS = 60  # check every minute
CSV_FILE = "signal_log.csv"  # file to log signals
SUMMARY_HOUR = 23
SUMMARY_MINUTE = 59

# Initialize exchange
exchange_class = getattr(ccxt, EXCHANGE_ID)
exchange = exchange_class({"enableRateLimit": True})

# Telegram function
def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode":"Markdown"}
    try:
        requests.post(url, data=payload)
    except Exception as e:
        print("Error sending message:", e)

# Convert OHLCV to DataFrame
def ohlcv_to_df(ohlcv):
    df = pd.DataFrame(ohlcv, columns=["ts","open","high","low","close","volume"])
    df["ts"] = pd.to_datetime(df["ts"], unit="ms")
    df.set_index("ts", inplace=True)
    return df

# Compute EMAs
def compute_emas(df, fast=FAST_EMA, slow=SLOW_EMA):
    df["ema_fast"] = df["close"].ewm(span=fast, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=slow, adjust=False).mean()
    return df

# Detect signal
def detect_signal(df):
    if len(df) < 3:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-2]
    if (prev["ema_fast"] <= prev["ema_slow"]) and (last["ema_fast"] > last["ema_slow"]):
        return "BUY"
    if (prev["ema_fast"] >= prev["ema_slow"]) and (last["ema_fast"] < last["ema_slow"]):
        return "SELL"
    return None

# Log signal to CSV
def log_signal(signal, price, timestamp):
    data = {"timestamp": [timestamp], "pair": [SYMBOL], "signal": [signal], "price": [price]}
    df = pd.DataFrame(data)
    if not os.path.isfile(CSV_FILE):
        df.to_csv(CSV_FILE, index=False)
    else:
        df.to_csv(CSV_FILE, mode='a', header=False, index=False)

# Send past signals on startup
def send_past_signals():
    if not os.path.isfile(CSV_FILE):
        print("No past signals to send.")
        return

    df = pd.read_csv(CSV_FILE, parse_dates=["timestamp"])
    if df.empty:
        print("No past signals to send.")
        return

    text = "*📜 Past Signals*\n\n"
    for _, row in df.iterrows():
        ts = pd.to_datetime(row["timestamp"]).strftime("%Y-%m-%d %H:%M")
        text += f"{ts} | {row['pair']} | {row['signal']} | Price: {row['price']:.8f}\n"

    send_telegram(text)
    print("Sent past signals to Telegram.")

# Send daily summary
def send_daily_summary():
    if not os.path.isfile(CSV_FILE):
        print("No signals to summarize today.")
        return

    df = pd.read_csv(CSV_FILE, parse_dates=["timestamp"])
    today = pd.Timestamp.utcnow().normalize()
    today_signals = df[df["timestamp"] >= today]

    if today_signals.empty:
        print("No signals today to send.")
        return

    text = "*📊 Daily Signal Summary*\n\n"
    for _, row in today_signals.iterrows():
        ts = pd.to_datetime(row["timestamp"]).strftime("%H:%M")
        text += f"{ts} | {row['pair']} | {row['signal']} | Price: {row['price']:.8f}\n"

    send_telegram(text)
    print("Daily summary sent.")

# Main loop
def main():
    print("📈 Starting EMA Signal Bot with CSV logging, past signals, and daily summary...")

    # Send all past signals immediately
    send_past_signals()

    last_signal = None

    while True:
        now = datetime.utcnow()
        try:
            ohlcv = exchange.fetch_ohlcv(SYMBOL, timeframe=TIMEFRAME, limit=200)
            df = ohlcv_to_df(ohlcv)
            df = compute_emas(df, FAST_EMA, SLOW_EMA)
            signal = detect_signal(df)
            price = df["close"].iloc[-1]

            if signal and signal != last_signal:
                text = f"*{signal} Signal*\nPair: `{SYMBOL}`\nPrice: {price:.8f}\nTime: {now.isoformat()}Z\nStrategy: EMA {FAST_EMA}/{SLOW_EMA}"
                send_telegram(text)
                log_signal(signal, price, now)
                print(now, "Signal:", signal, "Price:", price)
                last_signal = signal
            else:
                print(now, "No new signal. Last signal:", last_signal)

            # Check if it's time to send daily summary
            if now.hour == SUMMARY_HOUR and now.minute == SUMMARY_MINUTE:
                send_daily_summary()
                time.sleep(60)

        except Exception as e:
            print("Error:", e)

        time.sleep(POLL_SECONDS)

if __name__ == "__main__":
    main()



