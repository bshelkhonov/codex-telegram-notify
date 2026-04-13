#!/usr/bin/env python3
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


TELEGRAM_ENDPOINT = "https://api.telegram.org/bot{token}/sendMessage"
MAX_MESSAGE_LENGTH = 3800


def _escape_markdown_v2(text: str) -> str:
    escaped = []
    special_chars = set(r"_*[]()~`>#+-=|{}.!\\")
    for char in text:
        if char in special_chars:
            escaped.append("\\" + char)
        else:
            escaped.append(char)
    return "".join(escaped)


def _as_markdown_blockquote(text: str) -> str:
    lines = text.splitlines() or [text]
    return "\n".join(f"> {line}" for line in lines if line)


def _format_message(notification: dict) -> str:
    assistant_message = notification.get("last-assistant-message", "Turn Complete!")
    if not isinstance(assistant_message, str):
        assistant_message = str(assistant_message)

    thread_id = notification.get("thread-id", "unknown")
    turn_id = notification.get("turn-id", "unknown")
    cwd = notification.get("cwd", "")
    inputs = notification.get("input-messages", [])

    title = "*Codex Turn Complete*"
    assistant_body = _escape_markdown_v2(assistant_message[:700])
    parts = [
        title,
        "",
        "*Assistant*",
        _as_markdown_blockquote(assistant_body),
        "",
        f"*Thread:* `{_escape_markdown_v2(str(thread_id))}`",
        f"*Turn:* `{_escape_markdown_v2(str(turn_id))}`",
    ]

    if cwd:
        parts.append(f"*CWD:* `{_escape_markdown_v2(str(cwd))}`")

    if isinstance(inputs, list) and inputs:
        joined_inputs = " | ".join(
            str(item)
            for item in inputs
            if isinstance(item, (str, int, float, bool)) or item is None
        )
        if joined_inputs:
            parts.extend(
                [
                    "",
                    "*Input Preview*",
                    _as_markdown_blockquote(_escape_markdown_v2(joined_inputs[:300])),
                ]
            )

    message = "\n".join(parts)
    if len(message) > MAX_MESSAGE_LENGTH:
        message = message[:MAX_MESSAGE_LENGTH - 3] + "..."
    return message


def _send_telegram(token: str, chat_id: str, text: str) -> int:
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "MarkdownV2",
    }
    data = urllib.parse.urlencode(payload).encode("utf-8")
    request = urllib.request.Request(
        TELEGRAM_ENDPOINT.format(token=token),
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.status


def main() -> int:
    if len(sys.argv) != 2:
        print("notify.py expects exactly one JSON argument", file=sys.stderr)
        return 2

    try:
        notification = json.loads(sys.argv[1])
    except json.JSONDecodeError as exc:
        print(f"invalid json payload: {exc}", file=sys.stderr)
        return 2

    if not isinstance(notification, dict):
        print("notification payload must be a JSON object", file=sys.stderr)
        return 2

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print(
            "missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID environment variables",
            file=sys.stderr,
        )
        return 2

    message = _format_message(notification)

    try:
        _send_telegram(token, chat_id, message)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"telegram api error {exc.code}: {body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"telegram request failed: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"telegram request failed: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
