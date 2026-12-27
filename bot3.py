# استراتيجية الاختراق مع الاتجاه + إعادة الاختبار
# الاتجاه: السعر > EMA200 و EMA20 > EMA50
# الاختراق: إغلاق شمعة فوق قمة محورية سابقة، وحجمها +20% من متوسط 20 شمعة
# الإشارة: لا تُرسل إلا بعد أن يعود السعر لمنطقة الاختراق ويثبت فوقها (إعادة اختبار مؤكدة)
import os
from datetime import datetime, timezone
import requests

NAME = "اختراق مع الاتجاه + إعادة اختبار"
COINS = [c.strip().upper() for c in os.environ.get("COINS", "BTC,ETH,SOL,BNB,XRP,ADA,AVAX,LINK,DOT,LTC").split(",") if c.strip()]
INTERVAL = os.environ.get("INTERVAL", "4h")
CAPITAL = float(os.environ.get("CAPITAL", "1000"))
RISK_PCT = float(os.environ.get("RISK_PCT", "1"))
SUMMARY = os.environ.get("SUMMARY", "1") == "1"
TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
BASE = "https://api.mexc.com/api/v3/klines"
PIVOT = 5          # شموع على كل جانب لتعريف القمة المحورية
LOOKBACK = 10      # أقصى عمر للاختراق (بالشموع)
VOL_MULT = 1.2     # حجم الاختراق مقابل المتوسط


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


def is_pivot(h, i):
    return (all(h[i] > h[k] for k in range(i - PIVOT, i)) and
            all(h[i] > h[k] for k in range(i + 1, i + PIVOT + 1)))


def find_break(c, h, v, n):
    """أحدث اختراق خلال آخر LOOKBACK شمعة: يرجع (رقم شمعة الاختراق، مستوى القمة)."""
    for j in range(n - 1, n - 1 - LOOKBACK, -1):
        if v[j] < VOL_MULT * sma(v, 20, j - 1):
            continue
        for i in range(j - PIVOT - 1, max(j - 60, PIVOT) - 1, -1):
            if not is_pivot(h, i):
                continue
            level = h[i]
            if c[j] > level and all(c[k] <= level for k in range(i + 1, j)):
                return j, level
    return None


def analyze(coin):
    res = {"trend": False, "waiting": False, "ok": False, "msg": None}
    d = klines(coin + "USDT", INTERVAL, 300)
    if len(d) < 220:
        return res
    c = [x["c"] for x in d]
    h = [x["h"] for x in d]
    l = [x["l"] for x in d]
    v = [x["v"] for x in d]
    n = len(d) - 1
    e20, e50, e200 = ema(c, 20)[n], ema(c, 50)[n], ema(c, 200)[n]
    if not (c[n] > e200 and e20 > e50):
        return res
    res["trend"] = True
    br = find_break(c, h, v, n)
    if not br:
        return res
    j, level = br
    a = atr(h, l, c, 14)
    if any(c[k] <= level for k in range(j + 1, n + 1)):
        return res  # الاختراق فشل (إغلاق تحت المستوى)
    touched = [k for k in range(j + 1, n + 1) if l[k] <= level + 0.3 * a[k]]
    if not touched:
        res["waiting"] = True  # اختراق بانتظار إعادة الاختبار، بدون إشارة
        return res
    if touched != [n] or l[n] < level - 0.5 * a[n]:
        return res  # إعادة الاختبار حدثت سابقاً، أو الارتداد عميق جداً
    entry = c[n]
    stop = min(level, l[n]) - 0.5 * a[n]
    risk = entry - stop
    if risk <= 0:
        return res
    target = entry + 2 * risk
    size = CAPITAL * RISK_PCT / 100 / risk
    res["ok"] = True
    res["msg"] = (f"🔔 {NAME}\n{coin}/USDT ({INTERVAL})\n"
                  f"منطقة الاختراق: {level:.6g} (قبل {n - j} شموع)\n"
                  f"إعادة الاختبار مؤكدة ✅\n"
                  f"الدخول: {entry:.6g}\n"
                  f"الوقف: {stop:.6g} (-{risk / entry * 100:.2f}%)\n"
                  f"الهدف: {target:.6g} (عائد/مخاطرة 1:2)\n"
                  f"الحجم: {size:.6g} وحدة = {size * entry:.2f}$")
    return res


def main():
    if os.environ.get("TEST") == "1":
        send(f"✅ {NAME} تعمل وتتصل بتيليجرام.")
    scanned, uptrend, signals, waiting, errors = 0, 0, [], [], []
    for coin in COINS:
        try:
            r = analyze(coin)
            scanned += 1
            if r["trend"]:
                uptrend += 1
            if r["ok"]:
                signals.append(r["msg"])
            elif r["waiting"]:
                waiting.append(coin)
        except Exception as e:
            errors.append(coin)
            print(f"{coin}: {e}")
    for m in signals:
        send(m + "\n\n⚠️ راجع الأخبار الكبرى قبل الدخول. ليست توصية مالية.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"فُحص: {scanned}/{len(COINS)} | صاعدة: {uptrend} | بانتظار: {len(waiting)} | إشارات: {len(signals)} | أخطاء: {len(errors)}")
    if scanned == 0:
        send(f"⚠️ {NAME}: فشل الفحص ({now}). تعذّر جلب بيانات كل العملات.")
        raise SystemExit("فشل جلب البيانات لكل العملات")
    if SUMMARY:
        text = (f"📊 {NAME} - تم الفحص ({INTERVAL}) - {now}\n"
                f"العملات المفحوصة: {scanned} من {len(COINS)}\n"
                f"في اتجاه صاعد: {uptrend}\n")
        if waiting:
            text += f"⏳ اختراق بانتظار إعادة الاختبار (ليست إشارة): {', '.join(waiting)}\n"
        text += f"🔔 عدد الفرص المؤكدة: {len(signals)}" if signals else "لا توجد فرصة مؤكدة الآن."
        if errors:
            text += f"\n⚠️ تعذّر فحص: {', '.join(errors)}"
        send(text)


main()
