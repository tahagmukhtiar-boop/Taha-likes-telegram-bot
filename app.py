import os
import re
import hmac
import logging
from urllib.parse import urlparse

import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("taha-likes")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()
LIKES_API_URL = os.getenv("LIKES_API_URL", "").strip()
LIKES_API_KEY = os.getenv("LIKES_API_KEY", "").strip()
REQUEST_TIMEOUT = 15

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""


def telegram_send(chat_id, text):
    if not BOT_TOKEN:
        log.error("BOT_TOKEN is not configured")
        return
    try:
        response = requests.post(
            f"{TELEGRAM_API}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException:
        log.exception("Could not send Telegram message")


def call_authorized_likes_api(region, uid):
    """
    Connect only to an API you own or are explicitly authorized to use.
    Expected JSON response should contain a truthful result, for example:
    {"status":"success","likes_given":10,"likes_after":123}
    """
    if not LIKES_API_URL or not LIKES_API_KEY:
        return None, "Likes service is not configured yet."
    parsed = urlparse(LIKES_API_URL)
    if parsed.scheme != "https":
        return None, "The configured likes API must use HTTPS."

    try:
        response = requests.post(
            LIKES_API_URL,
            json={"region": region, "uid": uid},
            headers={"Authorization": f"Bearer {LIKES_API_KEY}"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            return None, "The likes service returned an invalid response."
        return data, None
    except requests.RequestException:
        log.exception("Authorized likes API request failed")
        return None, "Likes service is temporarily unavailable."
    except ValueError:
        return None, "Likes service returned invalid JSON."


def handle_text(text):
    parts = (text or "").strip().split()
    if not parts:
        return "Send /start to see available commands."

    command = parts[0].split("@")[0].lower()

    if command == "/start":
        return (
            "Welcome to TAHA Likes Bot!\\n\\n"
            "Commands:\\n"
            "/likes pk UID — request likes through the configured authorized API\\n"
            "/remain — check service status\\n"
            "/help — show commands"
        )

    if command in ("/help",):
        return (
            "Usage:\\n"
            "/likes pk 123456789\\n"
            "/remain\\n\\n"
            "Likes are only requested through an API you own or are authorized to use."
        )

    if command == "/remain":
        if LIKES_API_URL and LIKES_API_KEY:
            return "Likes service is configured. Remaining quota is available only if your authorized provider exposes it."
        return "Likes service is not configured. Add the authorized provider URL and API key in Vercel Environment Variables."

    if command == "/likes":
        if len(parts) != 3:
            return "Usage: /likes pk UID"
        region = parts[1].upper()
        uid = parts[2]
        if region not in {"PK", "IND", "BR", "US", "SAC", "NA", "BD"}:
            return "Unsupported region. Example: /likes pk 123456789"
        if not re.fullmatch(r"\d{5,20}", uid):
            return "Please enter a valid numeric player UID."
        data, error = call_authorized_likes_api(region, uid)
        if error:
            return error
        status = str(data.get("status", "")).lower()
        if status not in {"success", "ok"}:
            return f"Request was not confirmed by the likes provider. Details: {data.get('message', 'No details')}"
        given = data.get("likes_given", "not provided")
        after = data.get("likes_after", "not provided")
        return f"Likes request confirmed.\\nUID: {uid}\\nRegion: {region}\\nLikes given: {given}\\nLikes after: {after}"

    return "Unknown command. Send /help."


@app.get("/")
def home():
    return jsonify({"name": "TAHA Likes Bot", "status": "online", "webhook": "/webhook"})


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/webhook")
def webhook():
    if not BOT_TOKEN:
        return jsonify({"error": "Bot is not configured"}), 503

    if WEBHOOK_SECRET:
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(supplied, WEBHOOK_SECRET):
            return jsonify({"error": "Unauthorized"}), 401

    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = message.get("text", "")

    if chat_id is not None and text:
        telegram_send(chat_id, handle_text(text))

    return jsonify({"ok": True})


def set_telegram_webhook():
    """Run manually from a trusted local environment after deployment."""
    if not BOT_TOKEN or not os.getenv("PUBLIC_BASE_URL"):
        raise RuntimeError("Set BOT_TOKEN and PUBLIC_BASE_URL first")
    url = os.getenv("PUBLIC_BASE_URL").rstrip("/") + "/webhook"
    payload = {"url": url}
    if WEBHOOK_SECRET:
        payload["secret_token"] = WEBHOOK_SECRET
    response = requests.post(f"{TELEGRAM_API}/setWebhook", json=payload, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()
