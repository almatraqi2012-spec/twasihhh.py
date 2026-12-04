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

# --- [ المحرك التحليلي الخبير المطور (RSI + EMA + ATR) ] ---
def fetch_expert_analysis(symbol, min_score=0):
    s = symbol.upper().replace("#", "").strip()
    if not s.endswith("USDT"): 
        s += "USDT"
    endpoints = [
        (f"https://api.binance.com/api/v3/klines?symbol={s}&interval=1h&limit=120", "Binance 🟡"),
        (f"https://api.mexc.com/api/v3/klines?symbol={s}&interval=60m&limit=120", "MEXC 🟢")
    ]
    for url, source in endpoints:
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                df = pd.DataFrame(r.json()).astype(float)
                close = df[4]
                high = df[2]
                low = df[3]
                vol = df[5]
                
                cp = close.iloc[-1]
                
                # 1. المتوسطات الأسية للاتجاه
                ema20 = close.ewm(span=20, adjust=False).mean().iloc[-1]
                ema50 = close.ewm(span=50, adjust=False).mean().iloc[-1]
                
                # 2. حساب مؤشر القوة النسبية RSI (14)
                delta = close.diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss.replace(0, np.nan)
                rsi = (100 - (100 / (1 + rs))).iloc[-1]
                if pd.isna(rsi):
                    rsi = 50.0
                
                # 3. حساب مؤشر التذبذب ATR (14) للأهداف والوقف الذكي
                tr1 = high - low
                tr2 = (high - close.shift()).abs()
                tr3 = (low - close.shift()).abs()
                tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
                atr = tr.rolling(14).mean().iloc[-1]
                
                # 4. تحليل السيولة
                vol_avg = vol.rolling(20).mean().iloc[-1]
                vol_ratio = vol.iloc[-1] / vol_avg if vol_avg > 0 else 1.0
                vol_status = "انفجار سيولة قوي 🔥" if vol_ratio > 1.5 else ("سيولة نشطة ⚡" if vol_ratio > 1.1 else "سيولة مستقرة ⚖️")
                
                # 5. نظام التقييم وتحديد الإشارة (Score System)
                score = 50
                if cp > ema20:
                    side = "LONG 🚀"
                    if ema20 > ema50: score += 20
                    if 45 <= rsi <= 68: score += 15
                    elif rsi > 72: score -= 20  # تحذير تشبع شرائي
                    if vol_ratio > 1.2: score += 15
                    
                    tp1 = cp + (atr * 1.5)
                    tp2 = cp + (atr * 2.8)
                    sl = min(low.iloc[-10:].min(), cp - (atr * 1.3))
                else:
                    side = "SHORT 📉"
                    if ema20 < ema50: score += 20
                    if 32 <= rsi <= 55: score += 15
                    elif rsi < 28: score -= 20  # تحذير تشبع بيعي
                    if vol_ratio > 1.2: score += 15
                    
                    tp1 = cp - (atr * 1.5)
                    tp2 = cp - (atr * 2.8)
                    sl = max(high.iloc[-10:].max(), cp + (atr * 1.3))
                
                score = max(40, min(98, score))
                
                # فلتر الجودة للتوصيات التلقائية
                if score < min_score:
                    return None, None
                
                # تنسيق الأرقام بدقة مناسبة لسعر العملة
                decimals = 6 if cp < 0.01 else (4 if cp < 10 else 2)
                
                # ملاحظة فنية ذكية حسب RSI
                if rsi > 72 and "LONG" in side:
                    note = "⚠️ تشبع شرائي (RSI مرتفع) - ادخل بحذر"
                elif rsi < 28 and "SHORT" in side:
                    note = "⚠️ تشبع بيعي (RSI منخفض) - احتمال ارتداد"
                else:
                    note = "✅ توافق فني ممتاز مع الزخم والاتجاه"

                chart = f"https://www.tradingview.com/chart/?symbol={source.split()[0]}:{s}"
                msg = (f"🏛 **تقرير رادار القابضة المتطور ({source})**\n━━━━━━━━━━━━━━\n"
                       f"🪙 العملة: #{s}\n"
                       f"📊 الإشارة: **{side}** | القوة: **{score}%**\n\n"
                       f"📥 الدخول: `{round(cp, decimals)}`\n"
                       f"🎯 هدف أول: `{round(tp1, decimals)}`\n"
                       f"🎯 هدف ثاني: `{round(tp2, decimals)}`\n"
                       f"🛑 الوقف: `{round(sl, decimals)}`\n\n"
                       f"📈 مؤشر RSI: `{round(rsi, 1)}` | {vol_status}\n"
                       f"💡 التقييم: {note}\n━━━━━━━━━━━━━━\n"
                       f"📊 [عرض الشارت المباشر]({chart})")
                return msg, s
        except: 
            continue
    return None, None

# --- [ نظام العداد الذكي ] ---
def check_limit(uid):
    uid = str(uid)
    if int(uid) == OWNER_ID: 
        return True, 0
    
    today = datetime.datetime.now().strftime('%Y-%m-%d')
    if uid not in db["users"]: 
        db["users"][uid] = {"count": 0, "last_date": today}
    
    u_data = db["users"][uid]
    if u_data.get("last_date") != today:
        u_data["count"] = 0
        u_data["last_date"] = today
        save_db()

    limit = 6 if is_vip(uid) else 5
    if u_data["count"] >= limit: 
        return False, limit
    return True, u_data["count"]

# --- [ الواجهات ] ---
def main_menu():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    m.add("🔍 المحلل الذكي", "👑 اشتراك VIP", "👤 حسابي")
    return m

@bot.message_handler(commands=['start'])
def start_cmd(m):
    uid = str(m.chat.id)
    check_limit(uid)
    
    welcome_text = """🏛 **مرحباً بك في المحلل الذكي⚡**

النظام مخصص **فقط** لتحليل أسواق الكريبتو والمضاربة اللحظية:
🔶 منصة **Binance** (بينانس)
🟢 منصة **MEXC** (إم إي إكس سي)

**ماذا يقدم لك الرادار؟**
🎯 تحليل فني متقدم (EMA + RSI + ATR).
🔍 رادار لاقتناص السيولة والأهداف الذكية.
🚫 **تنبيه:** النظام لا يدعم أسواق الفوركس أو الأسهم حالياً.

**أقوى بوت تحليل وتوصيات في خدمتك! 🚀**"""
    
    bot.send_message(uid, welcome_text, reply_markup=main_menu(), parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text == "👤 حسابي")
def my_account(m):
    uid = str(m.chat.id)
    vip = is_vip(uid)
    _, count = check_limit(uid)
    limit = "6" if vip else "5"
    if int(uid) == OWNER_ID: 
        limit = "∞"
    
    msg = (f"👤 **معلومات حسابك**\n━━━━━━━━━━━━━━\n"
           f"🏆 الحالة: **{'👑 VIP' if vip else '🆓 مجاني'}**\n"
           f"📊 استهلاك اليوم: **{count}/{limit}**\n━━━━━━━━━━━━━━")
    bot.send_message(uid, msg, parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text in ["🔍 المحلل الذكي", "🔍 تحليل العمله", "🔍 تحليل العملة"])
def analysis_gate(m):
    uid = str(m.chat.id)
    allowed, current = check_limit(uid)
    if not allowed:
        return bot.send_message(uid, f"🚫 اكتملت حصتك اليومية ({current}/{current}). انتظر للغد.")
    
    msg = bot.send_message(uid, "📝 أرسل رمز العملة (مثال: BTC):")
    bot.register_next_step_handler(msg, run_analysis)

def run_analysis(m):
    uid = str(m.chat.id)
    if not m.text or m.text in ["🔍 المحلل الذكي", "🔍 تحليل العمله", "🔍 تحليل العملة", "👑 اشتراك VIP", "👤 حسابي"]: 
        return
    res, symbol = fetch_expert_analysis(m.text, min_score=0)
    if res:
        bot.send_message(uid, res, parse_mode="Markdown")
        db["users"][uid]["count"] += 1
        save_db()
    else: 
        bot.send_message(uid, "❌ العملة غير مدعومة حالياً.")

@bot.message_handler(func=lambda m: m.text == "👑 اشتراك VIP")
def vip_page(m):
    text = "💎 **عضوية رادار VIP (50$)**\n\n✅ 6 تحليلات خبيرة يومياً.\n✅ توصيات آلية عالية الدقة (Binance + MEXC) تصلك فوراً."
    mk = types.InlineKeyboardMarkup(row_width=1)
    mk.add(types.InlineKeyboardButton("⚡ تفعيل تلقائي (OxaPay)", callback_data="pay_auto"),
           types.InlineKeyboardButton("📥 تفعيل يدوي (إرسال إيصال)", callback_data="pay_manual"))
    bot.send_message(m.chat.id, text, reply_markup=mk, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: True)
def handle_calls(call):
    uid = str(call.message.chat.id)
    if call.data == "pay_auto":
        payload = {"merchant": OXAPAY_MERCHANT_KEY, "amount": 50, "currency": "USDT", "description": uid}
        try:
            r = requests.post("https://api.oxapay.com/merchants/request", json=payload, timeout=10).json()
            if r.get("result") == 100:
                bot.send_message(uid, f"🔗 [اضغط هنا للدفع والتفعيل]({r.get('payLink')})", parse_mode="Markdown")
        except: 
            bot.send_message(uid, "⚠️ بوابة الدفع غير مستقرة.")
    elif call.data == "pay_manual":
        bot.send_message(uid, f"📥 حول **50$ USDT** لـ:\n`{MY_USDT_WALLET}`\nثم أرسل صورة الإيصال.", parse_mode="Markdown")
    elif call.data.startswith("dragon_"):
        target_id = call.data.split("_")[1]
        exp = (datetime.datetime.now() + datetime.timedelta(days=30)).strftime('%Y-%m-%d')
        db["vip_list"][target_id] = exp
        save_db()
        bot.send_message(target_id, f"👑 **تم تفعيل VIP بنجاح!**\nصالح حتى: {exp}", parse_mode="Markdown")
        bot.edit_message_caption(chat_id=OWNER_ID, message_id=call.message.message_id, caption=f"✅ تم تفعيل `{target_id}`")

@bot.message_handler(content_types=['photo'])
def handle_receipt(m):
    uid = str(m.chat.id)
    if int(uid) == OWNER_ID: 
        return
    admin_mk = types.InlineKeyboardMarkup()
    admin_mk.add(types.InlineKeyboardButton(f"✅ تفعيل {uid}", callback_data=f"dragon_{uid}"))
    bot.send_photo(OWNER_ID, m.photo[-1].file_id, caption=f"🖼 إيصال جديد من `{uid}`", reply_markup=admin_mk)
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
                        # فلترة أزواج USDT فقط واستبعاد العملات المستقرة
                        usdt_pairs = [
                            x for x in ticker 
                            if x['symbol'].endswith('USDT') 
                            and not any(st in x['symbol'] for st in ['USDC', 'FDUSD', 'TUSD', 'USDP', 'DAI'])
                        ]
                        top_movers = sorted(usdt_pairs, key=lambda x: float(x.get('priceChangePercent', 0)), reverse=True)[:15]
                        for item in top_movers:
                            # يشترط قوة إشارة 80% على الأقل لإرسال التوصية التلقائية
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
    
    print("📡 Radar V2000 Pro is LIVE, Active & Connected 24/7...")
    bot.infinity_polling(timeout=60, long_polling_timeout=30)
