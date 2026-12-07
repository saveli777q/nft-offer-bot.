
import os
import json
import time
import urllib.request
import urllib.parse

TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
API = f"https://api.telegram.org/bot{TOKEN}/"

CONTACTS_FILE = "contacts.json"
OFFERS_FILE = "offers.json"


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def api(method, data=None):
    payload = urllib.parse.urlencode(data or {}).encode()
    request = urllib.request.Request(
        API + method,
        data=payload
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.loads(response.read().decode())


contacts = load(CONTACTS_FILE)
offers = load(OFFERS_FILE)


def send(chat_id, text, keyboard=None, connection=None):
    data = {
        "chat_id": chat_id,
        "text": text
    }

    if keyboard:
        data["reply_markup"] = json.dumps(keyboard)

    if connection:
        data["business_connection_id"] = connection

    return api("sendMessage", data)


def answer(query_id, text):
    api("answerCallbackQuery", {
        "callback_query_id": query_id,
        "text": text
    })


def process_business_message(message):
    connection = message.get("business_connection_id")
    sender = message.get("from", {})
    username = sender.get("username")

    if not connection or not username:
        return

    contacts[username.lower()] = {
        "chat_id": message["chat"]["id"],
        "connection": connection
    }

    save(CONTACTS_FILE, contacts)


def create_offer(message):
    parts = message.get("text", "").split()

    if len(parts) != 5:
        send(
            message["chat"]["id"],
            "Формат команды:\n"
            "/плм @username ссылка цена ru/en/uk"
        )
        return

    _, username, url, price, language = parts

    if not url.startswith("https://t.me/nft/"):
        send(message["chat"]["id"], "Неверная ссылка на NFT.")
        return

    try:
        price = int(price)
        if not 1 <= price <= 100000:
            raise ValueError
    except ValueError:
        send(message["chat"]["id"], "Цена должна быть от 1 до 100000.")
        return

    language = language.lower()

    if language not in ("ru", "en", "uk"):
        send(message["chat"]["id"], "Язык: ru, en или uk.")
        return

    username = username.lstrip("@").lower()
    contact = contacts.get(username)

    if not contact:
        send(
            message["chat"]["id"],
            "Продавец пока не найден. Он должен сначала "
            "написать тебе в Telegram, чтобы система увидела чат."
        )
        return

    texts = {
        "ru": ("ПРЕДЛОЖЕНИЕ ПОКУПКИ NFT",
               "Цена", "Принять", "Отклонить"),
        "en": ("NFT PURCHASE OFFER",
               "Price", "Accept", "Decline"),
        "uk": ("ПРОПОЗИЦІЯ КУПІВЛІ NFT",
               "Ціна", "Прийняти", "Відхилити")
    }

    title, price_label, accept, reject = texts[language]

    text = (
        f"🎁 {title}\n\n"
        f"NFT: {url.split('/')[-1]}\n"
        f"🔗 {url}\n\n"
        f"⭐ {price_label}: {price} Stars\n"
        f"⏳ 24 hours\n\n"
        "Ручная оплата после подтверждения передачи NFT."
    )

    keyboard = {
        "inline_keyboard": [[
            {"text": "✅ " + accept, "callback_data": "accept"},
            {"text": "❌ " + reject, "callback_data": "reject"}
        ]]
    }

    result = send(
        contact["chat_id"],
        text,
        keyboard,
        contact["connection"]
    )

    if result.get("ok"):
        send(message["chat"]["id"], "Предложение отправлено.")
    else:
        send(message["chat"]["id"], "Ошибка отправки: " +
             str(result.get("description", "неизвестная ошибка")))


def main():
    offset = 0
    print("NFT Offer Bot started")

    while True:
        try:
            updates = api("getUpdates", {
                "offset": offset,
                "timeout": 30,
                "allowed_updates": json.dumps([
                    "message",
                    "business_message",
                    "callback_query"
                ])
            })

            for update in updates.get("result", []):
                offset = update["update_id"] + 1

                if "business_message" in update:
                    process_business_message(update["business_message"])

                if "message" in update:
                    message = update["message"]

                    if message.get("from", {}).get("id") == OWNER_ID:
                        if message.get("text", "").startswith("/плм"):
                            create_offer(message)

                if "callback_query" in update:
                    query = update["callback_query"]
                    data = query.get("data")

                    answer(query["id"], "Нажатие получено")

                    if data in ("accept", "reject"):
                        print("Seller action:", data, query.get("from", {}).get("id"))

        except Exception as error:
            print("ERROR:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
