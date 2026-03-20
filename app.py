from flask import Flask, request, jsonify
import requests
from datetime import datetime
from collections import deque

app = Flask(__name__)

# =============================
# CONFIG
# =============================

IG_USER_ID = "17841480286138746"
ACCESS_TOKEN = "YOUR_TOKEN"
VERIFY_TOKEN = "my_VERIFY_TOKEN"

BASE_URL = "https://graph.facebook.com/v21.0"

notification_log = deque(maxlen=500)
replied_comments = set()

SPAM_KEYWORDS = ["spam", "hate", "bad", "ugly", "idiot"]

REPLY_RULES = [
    (["hi","hello"],"Hello 👋 Thanks for comment"),
    (["price","cost"],"Please check DM for price"),
    (["link"],"Link sent in DM"),
    (["nice","love"],"Thank you ❤️"),
]

DEFAULT_REPLY = "Thanks for commenting 😊"


# =============================
# HELPER FUNCTIONS
# =============================

def is_spam(text):

    text = text.lower()

    for w in SPAM_KEYWORDS:
        if w in text:
            return True

    return False


def get_reply(text):

    text = text.lower()

    for keys, msg in REPLY_RULES:
        for k in keys:
            if k in text:
                return msg

    return DEFAULT_REPLY


def log_event(type_, status, user, text):

    notification_log.appendleft({
        "time": datetime.utcnow().strftime("%H:%M:%S"),
        "type": type_,
        "status": status,
        "user": user,
        "text": text
    })


# =============================
# API CALLS
# =============================

def reply_comment(comment_id, msg):

    url = f"{BASE_URL}/{comment_id}/replies"

    r = requests.post(
        url,
        data={
            "message": msg,
            "access_token": ACCESS_TOKEN
        }
    )

    return r.status_code == 200


def send_dm(user_id, msg):

    url = f"{BASE_URL}/{IG_USER_ID}/messages"

    r = requests.post(
        url,
        json={
            "recipient": {"id": user_id},
            "message": {"text": msg},
            "access_token": ACCESS_TOKEN
        }
    )

    return r.status_code == 200


# =============================
# VERIFY
# =============================

@app.route("/webhook", methods=["GET"])
def verify():

    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200

    return "fail", 403


# =============================
# RECEIVE WEBHOOK
# =============================

@app.route("/webhook", methods=["POST"])
def webhook():

    data = request.json

    for entry in data.get("entry", []):

        # COMMENTS
        for change in entry.get("changes", []):

            if change.get("field") == "comments":

                value = change["value"]

                cid = value.get("id")
                text = value.get("text","")
                user = value.get("from",{}).get("username","user")

                if cid in replied_comments:
                    continue

                if is_spam(text):

                    log_event("comment","spam",user,text)
                    continue

                reply = get_reply(text)

                ok = reply_comment(cid, reply)

                if ok:

                    replied_comments.add(cid)

                    log_event("comment","replied",user,text)

        # DM
        for msg in entry.get("messaging", []):

            sender = msg.get("sender",{}).get("id")

            text = msg.get("message",{}).get("text","")

            if not text:
                continue

            reply = get_reply(text)

            ok = send_dm(sender, reply)

            if ok:
                log_event("dm","sent",sender,text)

    return jsonify({"ok":True})


# =============================
# DASHBOARD
# =============================

@app.route("/")
def home():
    return "INSTAGRAM BOT RUNNING"


@app.route("/stats")
def stats():

    return {
        "total": len(notification_log),
        "replied": len(replied_comments)
    }


@app.route("/dashboard")
def dash():

    html = "<h1>Dashboard</h1><table border=1>"

    for e in notification_log:

        html += f"<tr><td>{e['time']}</td><td>{e['type']}</td><td>{e['user']}</td><td>{e['status']}</td><td>{e['text']}</td></tr>"

    html += "</table>"

    return html


# =============================
# RUN
# =============================

if __name__ == "__main__":

    app.run(host="0.0.0.0", port=10000)