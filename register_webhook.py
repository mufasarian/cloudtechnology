"""Register the Telegram webhook without putting credentials in shell history."""

import argparse
from getpass import getpass
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url", help="Yandex Cloud HTTPS invoke URL")
    url = parser.parse_args().url
    parsed_url = urlsplit(url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.path not in ("", "/"):
        parser.error("Use the base HTTPS invoke URL")

    token = getpass("BotFather token: ")
    secret = getpass("Lockbox webhook secret: ")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        parser.error("Invalid BotFather token format")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret):
        parser.error("Invalid webhook secret format")

    data = json.dumps({
        "url": url.rstrip("/") + "/webhook",
        "secret_token": secret,
        "allowed_updates": ["message"],
    }).encode()
    request = Request(
        f"https://api.telegram.org/bot{token}/setWebhook",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = json.load(response)
    except HTTPError as error:
        raise SystemExit(f"Telegram rejected setWebhook (HTTP {error.code})") from None
    except (URLError, TimeoutError, ValueError):
        raise SystemExit("Could not read Telegram setWebhook response") from None

    if result.get("ok") is not True or result.get("result") is not True:
        raise SystemExit("Telegram did not confirm webhook registration")
    print("Telegram confirmed webhook registration. Send /start to the bot.")


if __name__ == "__main__":
    main()
