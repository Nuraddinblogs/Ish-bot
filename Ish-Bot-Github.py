"""
ish.mehnat.uz -> Telegram kanalga avtomatik yuborish boti
API: https://ishapi.mehnat.uz/api/v1/vacancies?per_page=20&...
Ishlash tartibi:
1. BOT_TOKEN va CHAT_ID ni to'ldir
2. python ish_bot.py deb ishga tushir
3. Har 30 daqiqada tekshiradi, yangi vakansiya chiqsa kanalga yuboradi
"""

import requests
import time
import json
import os

# ========== SOZLAMALAR - SHU YERNI TO'LDIR ==========
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")  # @BotFather dan olgan token
CHAT_ID = os.environ.get("CHAT_ID", "")  # Kanal ID, masalan -1001234567890
# ======================================================

# Sen bergan API - per_page ni 20 ga oshirdim, har safar 20 ta eng yangisini oladi
API_URL = "https://ishapi.mehnat.uz/api/v1/vacancies?per_page=20&kodp_keys=[]&pagination_type=simplePaginate&sort_key=created_at&is_reserved=0&for_students=0&page=1"

SEEN_FILE = "yuborilgan.json"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def get_first(d, keys, default=""):
    """Lug'atdan bir nechta mumkin bo'lgan kalitdan birinchisini topadi"""
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] not in (None, "", []):
            v = d[k]
            # Agar ichki lug'at bo'lsa, name ni ol
            if isinstance(v, dict):
                return v.get("name") or v.get("title") or str(v)
            return str(v)
    return default

def format_message(v):
    lavozim = get_first(v, ["position_name", "position", "lavozim", "name", "title", "vacancy_name"], "Yangi ish o'rni")
    tashkilot = get_first(v, ["organization_name", "organization", "tashkilot", "company", "employer"], "")
    hudud = get_first(v, ["region_name", "region", "hudud", "district_name"], "")
    maosh = get_first(v, ["salary", "maosh", "salary_from", "wage"], "")
    # Maosh alohida maydonlarda bo'lishi mumkin: salary_from / salary_to
    if not maosh:
        f = get_first(v, ["salary_from"], "")
        t = get_first(v, ["salary_to"], "")
        if f or t:
            maosh = f"{f} - {t} so'm" if t else f"{f} so'm"
    vid = get_first(v, ["id", "kod", "vacancy_id"], "")
    link = f"https://ish.mehnat.uz/vacancies"
    # Agar ID bo'lsa to'g'ridan-to'g'ri vakansiya sahifasiga link qilishga harakat qilamiz
    # Saytning hozirgi tuzilishida ro'yxat sahifasi ishlaydi, shuning uchun ro'yxat linki qo'yildi

    matn = f"""📢 <b>YANGI ISH O'RNI!</b>

💼 <b>{lavozim}</b>"""

    if tashkilot:
        matn += f"\n🏢 {tashkilot}"
    if hudud:
        matn += f"\n📍 {hudud}"
    if maosh:
        matn += f"\n💰 Maosh: {maosh}"

    matn += f"""

👉 Batafsil: {link}

Manba: ish.mehnat.uz"""
    return matn, vid

def telegramga_yuborish(matn):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    r = requests.post(url, json={
        "chat_id": CHAT_ID,
        "text": matn,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }, timeout=20)
    print("Telegram javobi:", r.status_code, r.text[:200])
    return r.status_code == 200

def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, encoding="utf-8") as f:
                return set(json.load(f))
        except:
            return set()
    return set()

def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen), f, ensure_ascii=False)

def tekshirish(seen, first_run=False):
    print("Tekshirilmoqda...", API_URL[:80])
    r = requests.get(API_URL, headers=HEADERS, timeout=30)
    print("API status:", r.status_code)
    data = r.json()

    # API javob tuzilishini birinchi marta ko'rsatish (debug)
    if first_run:
        print("API javob kalitlari:", list(data.keys()) if isinstance(data, dict) else type(data))
        # Ichki tuzilmani ko'rish uchun birinchi elementni chop etamiz
        sample = None
        if isinstance(data, dict):
            for k in ["data", "vacancies", "items", "result"]:
                if k in data and isinstance(data[k], list) and data[k]:
                    sample = data[k][0]
                    break
            if not sample and isinstance(data.get("data"), dict):
                sample = data["data"]
        if sample:
            print("Namuna vakansiya:", json.dumps(sample, ensure_ascii=False)[:1000])

    items = []
    if isinstance(data, dict):
        if isinstance(data.get("data"), list):
            items = data["data"]
        elif isinstance(data.get("data"), dict) and isinstance(data["data"].get("data"), list):
            items = data["data"]["data"]
        elif isinstance(data.get("vacancies"), list):
            items = data["vacancies"]
        elif isinstance(data.get("items"), list):
            items = data["items"]
    elif isinstance(data, list):
        items = data

    print(f"Topildi: {len(items)} ta vakansiya")
    yangi = 0
    for v in items:
        matn, vid = format_message(v)
        # ID bo'lmasa butun matnni ID qilib olamiz
        key = vid if vid else matn[:100]
        if key in seen:
            continue
        # Birinchi ishga tushirishda eskilarini yubormaymiz, faqat eslab qolamiz
        if first_run:
            seen.add(key)
            continue
        if telegramga_yuborish(matn):
            seen.add(key)
            yangi += 1
            time.sleep(1)  # Telegram spam deb o'ylamasligi uchun 1 sek kutamiz
    save_seen(seen)
    print(f"Yangi yuborildi: {yangi} ta")
    return seen

if __name__ == "__main__":
    if BOT_TOKEN == "BOT_TOKENINGNI_SHU_YERGA_YOZ" or CHAT_ID == "-100XXXXXXXXXX":
        print("❌ Iltimos avval BOT_TOKEN va CHAT_ID ni to'ldir!")
        print("1. @BotFather -> /newbot -> token ol")
        print("2. Botni kanalingga admin qil")
        print("3. https://api.telegram.org/botTOKEN/getUpdates dan CHAT_ID ni ol")
    else:
        seen = load_seen()
        first = len(seen) == 0
        seen = tekshirish(seen, first_run=first)
        print("✅ Bir martalik tekshiruv tugadi. GitHub 30 daqiqadan keyin yana chaqiradi.")
