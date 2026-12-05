import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import time
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from quiz import QuizBot

DAV = "{DAV:}"
STATE = Path("/state/notifications.json")
DEADLINES = Path("/app/deadlines.json")
FOLDERS = {"Лекции": "Новая лекция", "Задания": "Новое задание", "Отчёты": "Сдан отчёт"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


opener = build_opener(NoRedirect())


def files_in(dav_url, folder, auth):
    url = f"{dav_url}/{quote(folder)}/"
    request = Request(url, method="PROPFIND", headers={
        "Authorization": f"Basic {auth}",
        "Depth": "1",
        "Content-Type": "application/xml",
    }, data=b'<propfind xmlns="DAV:"><prop><resourcetype/></prop></propfind>')
    with opener.open(request, timeout=15) as response:
        root = ElementTree.parse(response).getroot()
    files = set()
    for entry in root.findall(f"{DAV}response"):
        href = entry.findtext(f"{DAV}href")
        prop = entry.find(f"{DAV}propstat/{DAV}prop/{DAV}resourcetype")
        if href and prop is not None and prop.find(f"{DAV}collection") is None:
            files.add(unquote(urlsplit(href).path.rstrip("/").rsplit("/", 1)[-1]))
    return files


def telegram_call(token, method, **params):
    request = Request(f"https://api.telegram.org/bot{token}/{method}",
                      data=json.dumps(params).encode(),
                      headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=35 if method == "getUpdates" else 15) as response:
        payload = json.load(response)
    if payload.get("ok") is not True:
        raise ValueError(f"Telegram rejected {method}")
    return payload["result"]


def save(state):
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    temporary.replace(STATE)


def scan(state, dav_url, auth, cloud_url, notify):
    for folder, title in FOLDERS.items():
        current = files_in(dav_url, folder, auth)
        previous = state["files"].get(folder)
        if previous is None:
            state["files"][folder] = sorted(current)
            save(state)
            continue
        known = set(previous) & current
        for name in sorted(current - known):
            destination = "teacher" if folder == "Отчёты" else "group"
            notify(destination, f"{title}: {name}\nNextcloud: {cloud_url}/login?redirect_url=%2Fapps%2Ffiles%2F")
            known.add(name)
            state["files"][folder] = sorted(known)
            save(state)
        remaining = sorted(current)
        if state["files"][folder] != remaining:
            state["files"][folder] = remaining
            save(state)


def remind(state, cloud_url, notify, now):
    deadlines = json.loads(DEADLINES.read_text(encoding="utf-8"))
    for item in deadlines:
        due = datetime.fromisoformat(item["due"])
        if due.tzinfo is None:
            raise ValueError("Deadline requires a time zone")
        key = json.dumps([item["title"], due.astimezone(timezone.utc).isoformat()])
        if key not in state["reminders"] and now < due <= now + timedelta(hours=24):
            notify("group", f"Срок сдачи: {item['title']} — {item['due']}\n{cloud_url}/login?redirect_url=%2Fapps%2Ffiles%2F")
            state["reminders"].append(key)
            save(state)


def run_notifications(telegram, cloud_url, user, password, group):
    cloud_url = cloud_url.rstrip("/")
    if urlsplit(cloud_url).scheme != "https" and cloud_url != "http://nextcloud":
        raise SystemExit("Use HTTPS for Nextcloud outside the local Docker network")
    link_url = os.environ.get("NEXTCLOUD_LINK_URL", cloud_url).rstrip("/")

    teacher = os.environ.get("TELEGRAM_TEACHER_CHAT_ID")
    auth = base64.b64encode(f"{user}:{password}".encode()).decode()
    dav_url = f"{cloud_url}/remote.php/dav/files/{quote(user, safe='')}/{quote('Облачные технологии')}"
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {
        "files": {}, "reminders": [],
    }

    def notify(destination, text):
        chat_id = teacher if destination == "teacher" else group
        if chat_id:
            telegram("sendMessage", chat_id=chat_id, text=text)

    print("Nextcloud notifications worker started")
    while True:
        try:
            scan(state, dav_url, auth, link_url, notify)
        except (HTTPError, URLError, TimeoutError, ValueError, ElementTree.ParseError) as error:
            print(f"Nextcloud scan or Telegram delivery failed: {type(error).__name__}"
                  + (f" (HTTP {error.code})" if isinstance(error, HTTPError) else ""))
        try:
            remind(state, link_url, notify, datetime.now(timezone.utc))
        except (HTTPError, URLError, TimeoutError, ValueError, TypeError, KeyError) as error:
            print(f"Deadline reminder failed: {type(error).__name__}")
        time.sleep(60)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Set TELEGRAM_BOT_TOKEN to a valid BotFather token")

    def telegram(method, **params):
        return telegram_call(token, method, **params)

    notification_settings = tuple(os.environ.get(name) for name in (
        "NEXTCLOUD_URL", "NEXTCLOUD_USER", "NEXTCLOUD_APP_PASSWORD", "TELEGRAM_GROUP_CHAT_ID",
    ))
    if all(notification_settings):
        Thread(target=run_notifications, args=(telegram, *notification_settings), daemon=True).start()
    else:
        print("Quiz enabled. Nextcloud notifications require account credentials and a group ID.")

    quiz = QuizBot(STATE.with_name("quiz.sqlite3"), telegram, os.environ.get("TELEGRAM_TEACHER_CHAT_ID"))
    offset = 0
    while True:
        try:
            updates = telegram("getUpdates", offset=offset, timeout=25,
                               allowed_updates=["message", "callback_query"])
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            code = f" (HTTP {error.code})" if isinstance(error, HTTPError) else ""
            print(f"Telegram polling failed: {type(error).__name__}{code}")
            time.sleep(5)
            continue
        for update in updates:
            try:
                quiz.handle(update)
            except (HTTPError, URLError, TimeoutError, ValueError) as error:
                print(f"Quiz response failed: {type(error).__name__}")
            offset = update["update_id"] + 1


if __name__ == "__main__":
    main()
