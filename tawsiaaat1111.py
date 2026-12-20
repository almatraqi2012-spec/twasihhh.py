import base64
import requests
import telebot
import time
import json
import os
import threading
import datetime
import pandas as pd
import numpy as np
from telebot import types
from flask import Flask

# --- [ الإعدادات الكبرى - بياناتك ثابتة ] ---
API_TOKEN = os.environ.get('BOT_TOKEN')
GH_TOKEN = os.environ.get('GH_TOKEN')
GH_REPO = os.environ.get('GITHUB_REPOSITORY')
WORKFLOW_FILE = "main.yml"  # تأكد أن الاسم يطابق ملف الـ yaml في .github/workflows

OWNER_ID = 6016547718
MY_USDT_WALLET = "TLtLuhkU2kkkR1Wz1TtrBTpoNRTNviYpsA"
OXAPAY_MERCHANT_KEY = "CE8H0F-ISXBD2-RXHALY-KZXUZU"
DB_FILE = "radar_v2000_final.json"
OWNER_LINK = "https://t.me/HCICICVICIF9"  # ضع رابط حسابك على تليجرام
GUIDE_TEXT = (
    "📖 *كيفية استخدام البوت*\n"
    "━━━━━━━━━━━━━━\n"
    "1️⃣ *تحليل الكريبتو:* اضغط «🔍 المحلل الذكي» ثم أرسل رمز العملة (مثال: `BTC`).\n"
    "2️⃣ *تحليل الفوركس والذهب:* اضغط «💱 محلل الفوركس والذهب» ثم أرسل الزوج (مثال: `XAUUSD` أو `EURUSD`).\n"
    "3️⃣ *متابعة الرصيد:* اضغط «👤 حسابي» لمعرفة المتبقي من محاولاتك أو موعد انتهاء VIP.\n"
    "4️⃣ *الاشتراك في VIP:* اضغط «👑 اشتراك VIP» واختر التفعيل التلقائي أو أرسل صورة الإيصال بعد التحويل.\n"
    "• يُخصم العداد فقط عند نجاح التحليل.\n"
    "• المجاني: 5 تحليلات مدى الحياة | VIP: 5 تحليلات يومياً لمدة شهر."
)
bot = telebot.TeleBot(API_TOKEN)
app = Flask(__name__)

@app.route('/')
def index():
    return "Radar Pro Engine is Online & Active 🚀"

# --- [ نظام قاعدة البيانات المطور ] ---
def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {"users": {}, "vip_list": {}}

db = load_db()

def save_db():
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(db, f, indent=4, ensure_ascii=False)
    except:
        pass


def push_db_to_github():
    if not (GH_TOKEN and GH_REPO and os.path.exists(DB_FILE)):
        return
    url = f"https://api.github.com/repos/{GH_REPO}/contents/{DB_FILE}"
    headers = {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    try:
        with open(DB_FILE, "rb") as f:
            content_b64 = base64.b64encode(f.read()).decode("utf-8")
        sha = None
        r_get = requests.get(url, headers=headers, timeout=15)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
        payload = {
            "message": "Sync radar_v2000_final.json",
            "content": content_b64,
            "branch": "main"
        }
        if sha:
            payload["sha"] = sha
        r_put = requests.put(url, headers=headers, json=payload, timeout=15)
        print(f"DB sync status: {r_put.status_code}", flush=True)
    except Exception as e:
        print(f"DB sync error: {e}", flush=True)
        _last_push_time = 0

def sync_db_throttled(min_interval=60):
    global _last_push_time
    now = time.time()
    if now - _last_push_time >= min_interval:
        _last_push_time = now
        push_db_to_github()
        
# --- [ فحص الـ VIP والمالك ] ---
def is_vip(uid):
    uid = str(uid)
    if int(uid) == OWNER_ID:
        return True
    if uid in db["vip_list"]:
        try:
            exp = datetime.datetime.strptime(db["vip_list"][uid], '%Y-%m-%d')
            if datetime.datetime.now() < exp:
                return True
            else:
                del db["vip_list"][uid]
                save_db()
        except:
            return False
    return False

# --- [ المحرك التحليلي للكريبتو: فريم 4h + MACD + RSI + قمم وقيعان (بصيغة التداول بذكاء) ] ---
def fetch_expert_analysis(symbol, min_score=0):
    s = symbol.upper().replace("#", "").strip()
    if not s:
        return None, None
    if not s.endswith("USDT"):
        s += "USDT"

    endpoints_1h = [
        (f"https://api.binance.com/api/v3/klines?symbol={s}&interval=1h&limit=120", "Binance 🟡"),
        (f"https://api.mexc.com/api/v3/klines?symbol={s}&interval=60m&limit=120", "MEXC 🟢")
    ]
    endpoints_4h = [
        (f"https://api.binance.com/api/v3/klines?symbol={s}&interval=4h&limit=210", "Binance 🟡"),
        (f"https://api.mexc.com/api/v3/klines?symbol={s}&interval=240m&limit=210", "MEXC 🟢")
    ]

    for idx, (url_1h, source) in enumerate(endpoints_1h):
        try:
            r1 = requests.get(url_1h, timeout=12)
            if r1.status_code != 200:
                print(f"[1H fail {source} {s}]: status={r1.status_code}")
                continue

            raw1 = r1.json()
            if not isinstance(raw1, list) or len(raw1) < 30:
                continue

            df1 = pd.DataFrame(raw1).iloc[:, :6].astype(float)
            c1, h1, l1, v1 = df1[4], df1[2], df1[3], df1[5]
            cp = float(c1.iloc[-1])

            # محاولة جلب بيانات 4H لنفس المنصة كفلتر إضافي للاتجاه
            trend_4h_up = None
            try:
                url_4h, _ = endpoints_4h[idx]
                r4 = requests.get(url_4h, timeout=12)
                if r4.status_code == 200:
                    raw4 = r4.json()
                    if isinstance(raw4, list) and len(raw4) >= 50:
                        df4 = pd.DataFrame(raw4).iloc[:, :6].astype(float)
                        c4 = df4[4]
                        span_4h = 200 if len(c4) >= 200 else 50
                        ema_4h = float(c4.ewm(span=span_4h, adjust=False).mean().iloc[-1])
                        trend_4h_up = cp >= ema_4h
            except Exception as e4:
                print(f"[4H optional warning {source} {s}]: {e4}")

            ema20_1h = float(c1.ewm(span=20, adjust=False).mean().iloc[-1])
            ema50_1h = float(c1.ewm(span=50, adjust=False).mean().iloc[-1])

            # 1. حساب مؤشر RSI (14) بطريقة Wilder (EWM)
            delta = c1.diff()
            gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
            loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
            rs = gain / loss.replace(0, np.nan)
            rsi_series = 100 - (100 / (1 + rs))
            rsi = float(rsi_series.iloc[-1]) if not pd.isna(rsi_series.iloc[-1]) else 50.0

            # 2. حساب مؤشر MACD (12, 26, 9)
            ema12 = c1.ewm(span=12, adjust=False).mean()
            ema26 = c1.ewm(span=26, adjust=False).mean()
            macd_line = ema12 - ema26
            signal_line = macd_line.ewm(span=9, adjust=False).mean()
            macd_bullish = bool(macd_line.iloc[-1] > signal_line.iloc[-1])
            macd_text = "إيجابي 📈" if macd_bullish else "سلبي 📉"

            # 3. حساب مؤشر ATR (14) على فريم الساعة
            tr = pd.concat([
                h1 - l1,
                (h1 - c1.shift()).abs(),
                (l1 - c1.shift()).abs()
            ], axis=1).max(axis=1)
            atr_val = tr.rolling(14).mean().iloc[-1]
            atr = float(atr_val) if (not pd.isna(atr_val) and atr_val > 0) else max(cp * 0.01, 1e-8)

            # 4. مناطق الدعم والمقاومة لآخر 25 شمعة ساعة
            recent_low = float(l1.iloc[-25:-1].min()) if len(l1) > 25 else float(l1.min())
            recent_high = float(h1.iloc[-25:-1].max()) if len(h1) > 25 else float(h1.max())

            # 5. السيولة
            vol_avg = float(v1.rolling(20).mean().iloc[-1])
            vol_ratio = float(v1.iloc[-1]) / vol_avg if vol_avg > 0 else 1.0
            vol_status = "سيولة مرتفعة 🔥" if vol_ratio > 1.3 else "سيولة معتدلة ⚖️"

            # تحديد الاتجاه الأساسي وحساب التوافق
            if trend_4h_up is not None:
                is_long = trend_4h_up
            else:
                is_long = cp >= ema50_1h

            score = 50
            if is_long:
                side = "LONG 🚀"
                if cp >= ema20_1h:
                    score += 10
                if cp >= ema50_1h:
                    score += 10
                if macd_bullish:
                    score += 15
                else:
                    score -= 10
                if rsi < 65:
                    score += 15
                else:
                    score -= 15
                if vol_ratio > 1.2:
                    score += 10

                sl = min(recent_low * 0.997, cp - (atr * 1.8))
                risk = cp - sl
                if risk <= 0:
                    risk = atr * 1.5
                    sl = cp - risk

                tp1 = cp + (risk * 1.5)
                tp2 = max(recent_high, cp + (risk * 2.5))

                if rsi > 65:
                    note = "تجنب المطاردة - RSI مرتفع"
                elif not macd_bullish:
                    note = "الاتجاه صاعد لكن MACD يظهر تهدئة"
                else:
                    note = "توافق جيد مع الاتجاه وزخم MACD"
            else:
                side = "SHORT 📉"
                if cp <= ema20_1h:
                    score += 10
                if cp <= ema50_1h:
                    score += 10
                if not macd_bullish:
                    score += 15
                else:
                    score -= 10
                if rsi > 35:
                    score += 15
                else:
                    score -= 15
                if vol_ratio > 1.2:
                    score += 10

                sl = max(recent_high * 1.003, cp + (atr * 1.8))
                risk = sl - cp
                if risk <= 0:
                    risk = atr * 1.5
                    sl = cp + risk

                tp1 = cp - (risk * 1.5)
                tp2 = min(recent_low, cp - (risk * 2.5))

                if rsi < 35:
                    note = "تجنب البيع في قاع - RSI منخفض"
                elif macd_bullish:
                    note = "الاتجاه هابط لكن MACD يظهر ارتداداً"
                else:
                    note = "توافق جيد مع الاتجاه وزخم MACD"

            score = max(35, min(95, score))
            if score < min_score:
                return None, None

            decimals = 6 if cp < 0.01 else (4 if cp < 10 else 2)
            chart = f"https://www.tradingview.com/chart/?symbol={source.split()[0]}:{s}"

            msg = (f"📉التداول بذكاء 📈 ({source})\n━━━━━━━━━━━━━━\n"
                   f"🪙 العملة: #{s}\n"
                   f"📊 الإشارة: **{side}** | التوافق: **{score}%**\n\n"
                   f"📥 الدخول: `{round(cp, decimals)}`\n"
                   f"🎯 هدف أول: `{round(tp1, decimals)}`\n"
                   f"🎯 هدف ثاني: `{round(tp2, decimals)}`\n"
                   f"🛑 الوقف: `{round(sl, decimals)}`\n\n"
                   f"📈 RSI: `{round(rsi, 1)}` | MACD: `{macd_text}`\n"
                   f"💧 السيولة: {vol_status}\n"
                   f"💡 ملاحظة: {note}\n━━━━━━━━━━━━━━\n"
                   f"📊 [عرض الشارت المباشر]({chart})")
            return msg, s
        except Exception as e:
            print(f"[Error in fetch_expert_analysis {source} {s}]: {e}")
            continue
    return None, None

# --- [ محرك تحليل الفوركس والذهب والسلع والمؤشرات المستقل ] ---
SPECIAL_FX_MAP = {
    "GOLD": "GC=F",
    "XAUUSD": "GC=F",
    "SILVER": "SI=F",
    "XAGUSD": "SI=F",
    "OIL": "CL=F",
    "USOIL": "CL=F",
    "BRENT": "BZ=F",
    "NATGAS": "NG=F",
    "NG": "NG=F",
    "COPPER": "HG=F",
    "US30": "^DJI",
    "DJI": "^DJI",
    "NAS100": "^IXIC",
    "NDX": "^IXIC",
    "SPX500": "^GSPC",
    "US500": "^GSPC",
    "DXY": "DX-Y.NYB"
}

def resolve_fx_symbol(raw_symbol):
    clean = raw_symbol.upper().replace("/", "").replace("-", "").replace("#", "").strip()
    if not clean:
        return None, None
    if clean in SPECIAL_FX_MAP:
        return clean, SPECIAL_FX_MAP[clean]
    if clean.endswith("=X") or clean.endswith("=F") or clean.startswith("^"):
        return clean.replace("=X", ""), clean
    return clean, f"{clean}=X"

def fetch_forex_analysis(symbol):
    clean_sym, yf_sym = resolve_fx_symbol(symbol)
    if not clean_sym or not yf_sym:
        return None

    headers = {"User-Agent": "Mozilla/5.0"}
    url_1h = f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_sym}?interval=1h&range=15d"
    url_4h = f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_sym}?interval=1h&range=60d"

    try:
        r1 = requests.get(url_1h, headers=headers, timeout=12)
        if r1.status_code != 200:
            print(f"[Forex 1H fail {clean_sym} ({yf_sym})]: status={r1.status_code}")
            return None

        data1 = r1.json().get("chart", {}).get("result")
        if not data1:
            return None

        quote1 = data1[0]["indicators"]["quote"][0]
        df1 = pd.DataFrame({
            "close": quote1.get("close", []),
            "high": quote1.get("high", []),
            "low": quote1.get("low", [])
        }).dropna()

        if len(df1) < 35:
            return None

        c1, h1, l1 = df1["close"].astype(float), df1["high"].astype(float), df1["low"].astype(float)
        cp = float(c1.iloc[-1])

        trend_4h_up = None
        try:
            r4 = requests.get(url_4h, headers=headers, timeout=12)
            if r4.status_code == 200:
                data4 = r4.json().get("chart", {}).get("result")
                if data4:
                    q4 = data4[0]["indicators"]["quote"][0]
                    c4_series = pd.Series(q4.get("close", [])).dropna().astype(float)
                    c4 = c4_series.iloc[::4]
                    if len(c4) >= 50:
                        span_4h = 200 if len(c4) >= 200 else 50
                        ema_4h = float(c4.ewm(span=span_4h, adjust=False).mean().iloc[-1])
                        trend_4h_up = cp >= ema_4h
        except Exception as e4:
            print(f"[Forex 4H warning {clean_sym}]: {e4}")

        ema20 = float(c1.ewm(span=20, adjust=False).mean().iloc[-1])
        ema50 = float(c1.ewm(span=50, adjust=False).mean().iloc[-1])

        # 1. RSI (14) بطريقة Wilder
        delta = c1.diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi_val = (100 - (100 / (1 + rs))).iloc[-1]
        rsi = float(rsi_val) if not pd.isna(rsi_val) else 50.0

        # 2. MACD (12, 26, 9)
        macd_line = c1.ewm(span=12, adjust=False).mean() - c1.ewm(span=26, adjust=False).mean()
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_bullish = bool(macd_line.iloc[-1] > signal_line.iloc[-1])
        macd_text = "إيجابي 📈" if macd_bullish else "سلبي 📉"

        # 3. ATR (14)
        tr = pd.concat([
            h1 - l1,
            (h1 - c1.shift()).abs(),
            (l1 - c1.shift()).abs()
        ], axis=1).max(axis=1)
        atr_val = tr.rolling(14).mean().iloc[-1]
        atr = float(atr_val) if (not pd.isna(atr_val) and atr_val > 0) else max(cp * 0.003, 1e-6)

        # 4. مناطق الدعم والمقاومة
        recent_low = float(l1.iloc[-25:-1].min()) if len(l1) > 25 else float(l1.min())
        recent_high = float(h1.iloc[-25:-1].max()) if len(h1) > 25 else float(h1.max())

        is_long = trend_4h_up if trend_4h_up is not None else (cp >= ema50)
        score = 50

        if is_long:
            side = "LONG 🚀"
            if cp >= ema20:
                score += 10
            if cp >= ema50:
                score += 10
            if macd_bullish:
                score += 15
            else:
                score -= 10
            if rsi < 65:
                score += 15
            else:
                score -= 15

            sl = min(recent_low * 0.999, cp - (atr * 1.8))
            risk = cp - sl if (cp - sl) > 0 else (atr * 1.5)
            tp1 = cp + (risk * 1.5)
            tp2 = max(recent_high, cp + (risk * 2.5))

            if rsi > 65:
                note = "تجنب المطاردة - RSI مرتفع"
            elif not macd_bullish:
                note = "الاتجاه صاعد لكن MACD يظهر تهدئة"
            else:
                note = "توافق جيد مع الاتجاه وزخم MACD"
        else:
            side = "SHORT 📉"
            if cp <= ema20:
                score += 10
            if cp <= ema50:
                score += 10
            if not macd_bullish:
                score += 15
            else:
                score -= 10
            if rsi > 35:
                score += 15
            else:
                score -= 15

            sl = max(recent_high * 1.001, cp + (atr * 1.8))
            risk = sl - cp if (sl - cp) > 0 else (atr * 1.5)
            tp1 = cp - (risk * 1.5)
            tp2 = min(recent_low, cp - (risk * 2.5))

            if rsi < 35:
                note = "تجنب البيع في قاع - RSI منخفض"
            elif macd_bullish:
                note = "الاتجاه هابط لكن MACD يظهر ارتداداً"
            else:
                note = "توافق جيد مع الاتجاه وزخم MACD"

        score = max(35, min(95, score))
        decimals = 2 if cp > 500 else (3 if cp > 50 else 5)
        chart = f"https://www.tradingview.com/chart/?symbol=FX:{clean_sym}"

        msg = (f"📉التداول بذكاء 📈 (Forex 💱)\n━━━━━━━━━━━━━━\n"
               f"💱 الزوج: #{clean_sym}\n"
               f"📊 الإشارة: **{side}** | التوافق: **{score}%**\n\n"
               f"📥 الدخول: `{round(cp, decimals)}`\n"
               f"🎯 هدف أول: `{round(tp1, decimals)}`\n"
               f"🎯 هدف ثاني: `{round(tp2, decimals)}`\n"
               f"🛑 الوقف: `{round(sl, decimals)}`\n\n"
               f"📈 RSI: `{round(rsi, 1)}` | MACD: `{macd_text}`\n"
               f"💡 ملاحظة: {note}\n━━━━━━━━━━━━━━\n"
               f"📊 [عرض الشارت المباشر]({chart})")
        return msg
    except Exception as e:
        print(f"[Forex Error {clean_sym}]: {e}")
        return None

# --- [ نظام العداد الأصلي: 5 مجانية مدى الحياة + 5 يومية لـ VIP لمدة شهر ] ---
def check_limit(uid):
    uid = str(uid)
    if int(uid) == OWNER_ID:
        return True, "OK", 0

    today = datetime.datetime.now().strftime('%Y-%m-%d')
    if uid not in db["users"]:
        db["users"][uid] = {
            "free_used": 0,
            "vip_used": 0,
            "vip_date": today
        }
        save_db()

    u_data = db["users"][uid]
    u_data.setdefault("free_used", 0)
    u_data.setdefault("vip_used", 0)
    u_data.setdefault("vip_date", today)

    if uid in db["vip_list"]:
        try:
            exp = datetime.datetime.strptime(db["vip_list"][uid], '%Y-%m-%d')
            if datetime.datetime.now() < exp:
                if u_data.get("vip_date") != today:
                    u_data["vip_used"] = 0
                    u_data["vip_date"] = today
                    save_db()

                if u_data["vip_used"] >= 5:
                    return False, "VIP_DAILY_LIMIT", 5
                return True, "VIP", u_data["vip_used"]
            else:
                del db["vip_list"][uid]
                save_db()
                return False, "VIP_EXPIRED", 5
        except Exception:
            return False, "VIP_EXPIRED", 5

    if u_data["free_used"] >= 5:
        return False, "FREE_EXPIRED", 5
    return True, "FREE", u_data["free_used"]


def consume_limit(uid, mode):
    uid = str(uid)
    if int(uid) == OWNER_ID:
        return
    today = datetime.datetime.now().strftime('%Y-%m-%d')
    u_data = db["users"].setdefault(uid, {"free_used": 0, "vip_used": 0, "vip_date": today})
    if mode == "VIP":
        if u_data.get("vip_date") != today:
            u_data["vip_used"] = 0
            u_data["vip_date"] = today
        u_data["vip_used"] += 1
    elif mode == "FREE":
        u_data["free_used"] += 1
    save_db()
    sync_db_throttled(60)


def handle_limit_block(uid, reason):
    if reason == "FREE_EXPIRED":
        bot.send_message(uid, "انتهت المجانيه يرجى الاشتراك في الفايب")
    elif reason == "VIP_DAILY_LIMIT":
        bot.send_message(uid, "اكتملت حصتك اليوميه يرجى المحاوله غداً")
    elif reason == "VIP_EXPIRED":
        bot.send_message(uid, "انتهى اشتراكك يرجى تجديد اشتراكك")

user_modes = {}

# --- [ الواجهات ] ---
MENU_BUTTONS = [
    "🔍 المحلل الذكي", "🔍 تحليل العمله", "🔍 تحليل العملة",
    "💱 محلل الفوركس والذهب", "👑 اشتراك VIP", "👤 حسابي"
]

def main_menu():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    m.add("🔍 المحلل الذكي", "💱 محلل الفوركس والذهب")
    m.add("👑 اشتراك VIP", "👤 حسابي")
    m.add("💬 الدعم والتعليمات")
    return m


@bot.message_handler(func=lambda m: m.text == "💬 الدعم والتعليمات")
def support_and_rules(m):
    support_line = (
        f"👤 للتواصل والدعم الفني: @{SUPPORT_USERNAME}"
        if SUPPORT_USERNAME
        else "👤 راسل المالك مباشرة في حال تأخر التفعيل أو وجود مشكلة في الإيصال."
    )
    msg = (
        "📌 *التعليمات والدعم الفني*\n"
        "━━━━━━━━━━━━━━\n"
        "• المجاني: 5 تحليلات مدى الحياة.\n"
        "• VIP (50$ / شهر): 5 تحليلات يومية + توصيات مفلترة.\n"
        "• التفعيل اليدوي: أرسل صورة الإيصال بعد التحويل إلى المحفظة وانتظر تأكيد المالك.\n"
        "• يُخصم العداد فقط عند نجاح التحليل.\n"
        f"{support_line}\n\n"
        f"{DISCLAIMER_TEXT}"
    )
    bot.send_message(m.chat.id, msg, parse_mode="Markdown")

@bot.message_handler(commands=['start'])
def start_cmd(m):
    uid = str(m.chat.id)
    check_limit(uid)

    welcome_text = (
        "🏛 *مرحباً بك في المحلل الذكي ⚡*\n\n"
        "النظام يدعم التحليل الفني بمسارين منفصلين:\n"
        "🔍 *المحلل الذكي:* للكريبتو (Binance 🟡 و MEXC 🟢).\n"
        "💱 *محلل الفوركس والذهب:* لأزواج العملات، الذهب، والسلع.\n\n"
        f"💬 للدعم والتواصل المباشر مع المالك: [اضغط هنا]({OWNER_LINK})\n"
        "📖 لمعرفة طريقة الاستخدام اضغط زر *📖 التعليمات*."
    )

    bot.send_message(
        uid,
        welcome_text,
        reply_markup=main_menu(),
        parse_mode="Markdown",
        disable_web_page_preview=True
    )
@bot.message_handler(func=lambda m: m.text == "👤 حسابي")
def my_account(m):
    uid = str(m.chat.id)
    vip = is_vip(uid)
    _, mode_or_reason, used = check_limit(uid)

    if int(uid) == OWNER_ID:
        status_txt = "👑 المالك"
        usage_txt = "∞"
        extra_txt = ""
    elif vip:
        status_txt = "👑 VIP"
        usage_txt = f"{used}/5 (يومي)"
        extra_txt = f"\n📅 ينتهي الاشتراك: `{db['vip_list'].get(uid, '')}`"
    else:
        status_txt = "🆓 مجاني"
        free_used = db.get("users", {}).get(uid, {}).get("free_used", 0)
        usage_txt = f"{free_used}/5 (مدى الحياة)"
        extra_txt = ""

    msg = (f"👤 **معلومات حسابك**\n━━━━━━━━━━━━━━\n"
           f"🏆 الحالة: **{status_txt}**\n"
           f"📊 الاستهلاك: **{usage_txt}**{extra_txt}\n━━━━━━━━━━━━━━")
    bot.send_message(uid, msg, parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text in ["🔍 المحلل الذكي", "🔍 تحليل العمله", "🔍 تحليل العملة"])
def analysis_gate(m):
    uid = str(m.chat.id)
    allowed, mode_or_reason, current = check_limit(uid)
    if not allowed:
        handle_limit_block(uid, mode_or_reason)
        return

    user_modes[uid] = mode_or_reason
    msg = bot.send_message(uid, "📝 أرسل رمز العملة (مثال: BTC):")
    bot.register_next_step_handler(msg, run_analysis)

def run_analysis(m):
    uid = str(m.chat.id)
    if not m.text or m.text in MENU_BUTTONS:
        return
    mode = user_modes.get(uid, "FREE")
    res, symbol = fetch_expert_analysis(m.text, min_score=0)
    if res:
        bot.send_message(uid, res, parse_mode="Markdown")
        consume_limit(uid, mode)
    else:
        bot.send_message(uid, "❌ العملة غير مدعومة حالياً.")

@bot.message_handler(func=lambda m: m.text == "💱 محلل الفوركس والذهب")
def forex_gate(m):
    uid = str(m.chat.id)
    allowed, mode_or_reason, current = check_limit(uid)
    if not allowed:
        handle_limit_block(uid, mode_or_reason)
        return

    user_modes[uid] = mode_or_reason
    msg = bot.send_message(uid, "💱 أرسل رمز زوج الفوركس أو الذهب (مثال: EURUSD أو GBPJPY أو XAUUSD):")
    bot.register_next_step_handler(msg, run_forex_analysis)

def run_forex_analysis(m):
    uid = str(m.chat.id)
    if not m.text or m.text in MENU_BUTTONS:
        return
    mode = user_modes.get(uid, "FREE")
    res = fetch_forex_analysis(m.text)
    if res:
        bot.send_message(uid, res, parse_mode="Markdown")
        consume_limit(uid, mode)
    else:
        bot.send_message(uid, "❌ الزوج غير مدعوم حالياً.")

@bot.message_handler(func=lambda m: m.text == "👑 اشتراك VIP")
def vip_page(m):
    text = "💎 **عضوية رادار VIP (50$)**\n\n✅ 5 تحليلات خبيرة يومياً لمدة شهر.\n✅ توصيات آلية عالية الدقة (Binance + MEXC) تصلك فوراً."
    mk = types.InlineKeyboardMarkup(row_width=1)
    mk.add(
        types.InlineKeyboardButton("⚡ تفعيل تلقائي (OxaPay)", callback_data="pay_auto"),
        types.InlineKeyboardButton("📥 تفعيل يدوي (إرسال إيصال)", callback_data="pay_manual")
    )
    bot.send_message(m.chat.id, text, reply_markup=mk, parse_mode="Markdown")


@bot.callback_query_handler(func=lambda c: c.data.startswith("pay_"))
def pay_cbs(c):
    print("PAY CLICK:", c.data, "from:", c.from_user.id, flush=True)
    uid = c.from_user.id
    try:
        bot.answer_callback_query(c.id)
    except Exception as e:
        print("Callback ack error:", e, flush=True)

    if c.data == "pay_auto":
        payload = {
            "merchant": OXAPAY_MERCHANT_KEY,
            "amount": 50,
            "currency": "USDT",
            "description": str(uid)
        }
        try:
            r = requests.post("https://api.oxapay.com/merchants/request", json=payload, timeout=15).json()
            print("OxaPay response:", r, flush=True)
            pay_link = r.get("payLink") or (r.get("data") or {}).get("payLink")
            if pay_link:
                mk = types.InlineKeyboardMarkup()
                mk.add(types.InlineKeyboardButton("💳 اضغط هنا للدفع والتفعيل", url=pay_link))
                bot.send_message(uid, "رابط الدفع الآلي جاهز:", reply_markup=mk)
            else:
                bot.send_message(uid, f"⚠️ تعذر إنشاء رابط الدفع: {r.get('message', 'تحقق من إعدادات OxaPay')}")
        except Exception as e:
            print("OxaPay error:", e, flush=True)
            bot.send_message(uid, "⚠️ بوابة الدفع غير مستقرة.")

    elif c.data == "pay_manual":
        bot.send_message(
            uid,
            f"📥 حول 50$ USDT لـ:\n`{MY_USDT_WALLET}`\nثم أرسل صورة الإيصال.",
            parse_mode="Markdown"
        )


@bot.callback_query_handler(func=lambda c: c.data.startswith("dragon_"))
def admin_dragon_confirm(c):
    print("ADMIN CLICK:", c.data, "from:", c.from_user.id, flush=True)
    if c.from_user.id != OWNER_ID:
        bot.answer_callback_query(c.id, "❌ هذا الزر للمالك فقط", show_alert=True)
        return

    target_id = c.data.split("_", 1)[1]
    exp = (datetime.datetime.now() + datetime.timedelta(days=30)).strftime('%Y-%m-%d')
    db["vip_list"][target_id] = exp
    save_db()
    push_db_to_github()
    try:
        bot.send_message(target_id, f"👑 **تم تفعيل VIP بنجاح!**\nصالح حتى: {exp}", parse_mode="Markdown")
    except Exception as e:
        print("Notify user error:", e, flush=True)

    try:
        bot.edit_message_caption(
            chat_id=c.message.chat.id,
            message_id=c.message.message_id,
            caption=f"✅ تم تفعيل {target_id} حتى {exp}"
        )
    except Exception as e:
        print("Edit caption error:", e, flush=True)

    bot.answer_callback_query(c.id, "تم التفعيل ✅")

@bot.message_handler(content_types=['photo'])
def handle_receipt(m):
    uid = str(m.chat.id)
    if int(uid) == OWNER_ID:
        return
    admin_mk = types.InlineKeyboardMarkup()
    admin_mk.add(types.InlineKeyboardButton(f"✅ تفعيل {uid}", callback_data=f"dragon_{uid}"))
    bot.send_photo(
        OWNER_ID,
        m.photo[-1].file_id,
        caption=f"🖼 إيصال جديد من `{uid}`",
        reply_markup=admin_mk,
        parse_mode="Markdown"
    )
    bot.send_message(uid, "✅ تم إرسال الإيصال للمراجعة.")
    
# --- [ محرك التوصيات الـ 6 الفائقة (يرسل فقط الصفقات بقوة 80% فأعلى) ] ---
def recommendation_loop():
    print("🚀 محرك التوصيات المطور انطلق...")
    sent_count = 0
    last_reset = datetime.datetime.now().day
    while True:
        try:
            now = datetime.datetime.now()
            if now.day != last_reset:
                sent_count = 0
                last_reset = now.day

            if sent_count < 6:
                response = requests.get("https://api.binance.com/api/v3/ticker/24hr", timeout=15)
                if response.status_code == 200:
                    ticker = response.json()
                    if isinstance(ticker, list):
                        usdt_pairs = [
                            x for x in ticker
                            if x['symbol'].endswith('USDT')
                            and not any(st in x['symbol'] for st in ['USDC', 'FDUSD', 'TUSD', 'USDP', 'DAI'])
                        ]
                        top_movers = sorted(usdt_pairs, key=lambda x: float(x.get('priceChangePercent', 0)), reverse=True)[:15]
                        for item in top_movers:
                            res, s = fetch_expert_analysis(item['symbol'], min_score=80)
                            if res:
                                vips = [u for u in db["vip_list"] if is_vip(u)]
                                vips.append(str(OWNER_ID))
                                for v_id in set(vips):
                                    try:
                                        bot.send_message(v_id, f"💎 **توصية VIP مفلترة ({sent_count+1}/6)**\n" + res, parse_mode="Markdown")
                                    except:
                                        pass
                                sent_count += 1
                                time.sleep(14400)
                                break
            time.sleep(600)
        except Exception as e:
            print(f"Error in loop: {e}")
            time.sleep(60)

# --- [ نظام التتابع المستمر في GitHub Actions ] ---
def auto_restart_watcher():
    time.sleep(5 * 3600 + 50 * 60)
    print("🔄 انتهت الدورة الزمنية، جاري حفظ البيانات وتشغيل النسخة التالية...")
    save_db()
    push_db_to_github()

    if GH_TOKEN and GH_REPO:
        url = f"https://api.github.com/repos/{GH_REPO}/actions/workflows/{WORKFLOW_FILE}/dispatches"
        headers = {
            "Authorization": f"Bearer {GH_TOKEN}",
            "Accept": "application/vnd.github.v3+json"
        }
        try:
            r = requests.post(url, headers=headers, json={"ref": "main"}, timeout=15)
            print(f"📡 استجابة قيت هاب لإعادة التشغيل: {r.status_code}")
        except Exception as e:
            print(f"❌ فشل طلب إعادة التشغيل: {e}")

    os._exit(0)

# --- [ تشغيل الخوادم والخدمات ] ---
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    print(f"📡 الويب سيرفر يعمل على بورت: {port}")
    app.run(host='0.0.0.0', port=port)

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    threading.Thread(target=recommendation_loop, daemon=True).start()
    threading.Thread(target=auto_restart_watcher, daemon=True).start()

    print("🔄 جاري بدء استقبال التحديثات من تليجرام...")
    print("📡 Radar V2000 Pro is LIVE, Active & Connected 24/7...")
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=30)
        except Exception as e:
            print(f"⚠️ انقطاع مؤقت في الاتصال، جاري إعادة المحاولة: {e}")
            time.sleep(5)
