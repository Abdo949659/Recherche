import math
import os
from datetime import datetime, timezone
import requests

COINS = [c.strip().upper() for c in os.environ.get("COINS", "BTC,ETH,SOL,BNB,XRP,ADA,AVAX,LINK,DOT,LTC").split(",") if c.strip()]
INTERVAL = os.environ.get("INTERVAL", "4h")
CAPITAL = float(os.environ.get("CAPITAL", "1000"))
RISK_PCT = float(os.environ.get("RISK_PCT", "1"))
SUMMARY = os.environ.get("SUMMARY", "1") == "1"
TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
BASE = "https://api.mexc.com/api/v3/klines"


def send(text):
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      data={"chat_id": CHAT_ID, "text": text}, timeout=15)
    r.raise_for_status()


def klines(symbol, interval, limit):
    r = requests.get(BASE, params={"symbol": symbol, "interval": interval, "limit": limit}, timeout=15)
    r.raise_for_status()
    data = r.json()[:-1]  # حذف الشمعة المفتوحة
    return [{"h": float(x[2]), "l": float(x[3]), "c": float(x[4]), "v": float(x[5])} for x in data]


def ema(vals, n):
    k = 2 / (n + 1)
    e = vals[0]
    out = [e]
    for x in vals[1:]:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def atr(h, l, c, n):
    tr = [h[0] - l[0]]
    for i in range(1, len(h)):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    return ema(tr, n)


def sma(a, n, i):
    return sum(a[i - n + 1:i + 1]) / n


def std(a, n, i):
    m = sma(a, n, i)
    return math.sqrt(sum((x - m) ** 2 for x in a[i - n + 1:i + 1]) / n)


def analyze(coin):
    sym = coin + "USDT"
    res = {"trend": False, "ok": False, "msg": None}
    d1 = klines(sym, "1d", 300)
    if len(d1) < 200 or d1[-1]["c"] <= ema([x["c"] for x in d1], 200)[-1]:
        return res
    res["trend"] = True
    d = klines(sym, INTERVAL, 200)
    c = [x["c"] for x in d]
    h = [x["h"] for x in d]
    l = [x["l"] for x in d]
    v = [x["v"] for x in d]
    n = len(d) - 1
    a20 = atr(h, l, c, 20)
    a14 = atr(h, l, c, 14)
    squeeze = any(4 * std(c, 20, i) < 3 * a20[i] for i in range(n - 8, n))
    breakout = c[n] > max(h[n - 20:n])
    volume = v[n] > 1.5 * sma(v, 20, n - 1)
    if not (squeeze and breakout and volume):
        return res
    entry = c[n]
    stop = entry - 1.5 * a14[n]
    risk = entry - stop
    target = entry + 2 * risk
    size = CAPITAL * RISK_PCT / 100 / risk
    res["ok"] = True
    res["msg"] = (f"🔔 {coin}/USDT ({INTERVAL})\n"
                  f"الدخول: {entry:.6g}\n"
                  f"الوقف: {stop:.6g} (-{risk / entry * 100:.2f}%)\n"
                  f"الهدف: {target:.6g} (عائد/مخاطرة 1:2)\n"
                  f"الحجم: {size:.6g} وحدة = {size * entry:.2f}$")
    return res


def main():
    if os.environ.get("TEST") == "1":
        send("✅ البوت يعمل ويتصل بتيليجرام.")
    scanned, uptrend, signals, errors = 0, 0, [], []
    for coin in COINS:
        try:
            r = analyze(coin)
            scanned += 1
            if r["trend"]:
                uptrend += 1
            if r["ok"]:
                signals.append(r["msg"])
        except Exception as e:
            errors.append(coin)
            print(f"{coin}: {e}")
    for m in signals:
        send(m + "\n\n⚠️ راجع الأخبار الكبرى قبل الدخول. ليست توصية مالية.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"فُحص: {scanned}/{len(COINS)} | صاعدة: {uptrend} | إشارات: {len(signals)} | أخطاء: {len(errors)}")
    if scanned == 0:
        send(f"⚠️ فشل الفحص ({now}): تعذّر جلب بيانات كل العملات.")
        raise SystemExit("فشل جلب البيانات لكل العملات")
    if SUMMARY:
        text = (f"📊 تم الفحص ({INTERVAL}) - {now}\n"
                f"العملات المفحوصة: {scanned} من {len(COINS)}\n"
                f"في اتجاه صاعد: {uptrend}\n")
        text += f"🔔 عدد الفرص: {len(signals)}" if signals else "لا توجد فرصة الآن."
        if errors:
            text += f"\n⚠️ تعذّر فحص: {', '.join(errors)}"
        send(text)


main()
