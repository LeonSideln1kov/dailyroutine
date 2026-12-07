"""Private Telegram account session and dialog helpers."""

from __future__ import annotations

import getpass
import os
import re
from pathlib import Path

from filelock import FileLock, Timeout
from telethon.sync import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.tl.functions.messages import GetForumTopicsRequest
from telethon.tl.types import Channel, Chat, User
from telethon.utils import get_peer_id


ROOT = Path.cwd()


def local_env() -> dict[str, str]:
    values = dict(os.environ)
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return values
    if env_file.is_symlink():
        raise SystemExit(".env must be a regular local file, not a symlink")
    try:
        env_file.chmod(0o600)
    except OSError:
        pass
    for line in env_file.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw = stripped.split("=", 1)
        values.setdefault(key.strip(), raw.strip().strip("\"'"))
    return values


def credentials() -> tuple[int, str]:
    env = local_env()
    raw_id = env.get("TELEGRAM_API_ID") or env.get("API_ID")
    api_hash = env.get("TELEGRAM_API_HASH") or env.get("API_HASH")
    if not raw_id or not api_hash:
        raise SystemExit("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env or your shell")
    try:
        api_id = int(raw_id)
    except ValueError as exc:
        raise SystemExit("TELEGRAM_API_ID must be an integer") from exc
    if api_id <= 0 or not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
        raise SystemExit("Telegram API credentials are malformed; check the local .env keys")
    return api_id, api_hash


def session_path(cfg: dict) -> Path:
    root = ROOT / cfg.get("data_dir", ".data")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root / "telegram-account"


def make_client(cfg: dict) -> TelegramClient:
    api_id, api_hash = credentials()
    return TelegramClient(str(session_path(cfg)), api_id, api_hash, flood_sleep_threshold=60)


def acquire_session_lock(cfg: dict) -> FileLock | None:
    lock = FileLock(str(session_path(cfg).with_name("telegram-account.lock")))
    try:
        lock.acquire(timeout=0)
    except Timeout:
        return None
    try:
        Path(lock.lock_file).chmod(0o600)
    except OSError:
        pass
    return lock


def protect_session(cfg: dict) -> None:
    path = session_path(cfg).with_suffix(".session")
    if path.exists():
        try:
            path.chmod(0o600)
        except OSError:
            pass


def login(cfg: dict) -> dict:
    lock = acquire_session_lock(cfg)
    if lock is None:
        raise SystemExit("The account session is in use by the collector; stop it before logging in.")
    client = make_client(cfg)
    try:
        client.connect()
        if not client.is_user_authorized():
            phone = input("Telegram phone number (international format): ").strip()
            client.send_code_request(phone)
            code = getpass.getpass("Telegram login code (hidden): ").strip()
            try:
                client.sign_in(phone=phone, code=code)
            except SessionPasswordNeededError:
                password = getpass.getpass("Telegram two-step verification password (hidden): ")
                client.sign_in(password=password)
        me = client.get_me()
        return {"user_id": me.id, "name": " ".join(filter(None, [me.first_name, me.last_name])),
                "username": me.username}
    finally:
        client.disconnect()
        protect_session(cfg)
        lock.release()


def logout(cfg: dict) -> None:
    path = session_path(cfg).with_suffix(".session")
    lock = acquire_session_lock(cfg)
    if lock is None:
        raise SystemExit("The account session is in use by the collector; stop it before logging out.")
    client = make_client(cfg)
    try:
        client.connect()
        if client.is_user_authorized():
            client.log_out()
    finally:
        client.disconnect()
        if path.exists():
            path.unlink()
        lock.release()


def chat_type(entity: object) -> str:
    if isinstance(entity, User):
        return "bot" if entity.bot else "private"
    if isinstance(entity, Chat):
        return "group"
    if isinstance(entity, Channel):
        if entity.broadcast:
            return "channel"
        if entity.megagroup:
            return "supergroup"
        return "channel"
    return type(entity).__name__.lower()


def chat_name(entity: object) -> str:
    if isinstance(entity, (Chat, Channel)):
        return entity.title or str(get_peer_id(entity))
    if isinstance(entity, User):
        return " ".join(filter(None, [entity.first_name, entity.last_name])) or entity.username or str(entity.id)
    return str(get_peer_id(entity))


def forum_topics(client: TelegramClient, entity: Channel) -> list[dict]:
    if not entity.forum:
        return []
    topics: list[dict] = []
    offset_date = None
    offset_id = 0
    offset_topic = 0
    while True:
        page = client(GetForumTopicsRequest(
            peer=entity, q="", offset_date=offset_date, offset_id=offset_id,
            offset_topic=offset_topic, limit=100))
        current = list(getattr(page, "topics", []))
        if not current:
            break
        for topic in current:
            topics.append({"topic_id": topic.id, "name": topic.title,
                           "closed": bool(getattr(topic, "closed", False)),
                           "pinned": bool(getattr(topic, "pinned", False))})
        if len(current) < 100:
            break
        last = current[-1]
        offset_date = last.date
        offset_id = int(getattr(last, "top_message", 0))
        offset_topic = int(last.id)
    if not any(t["topic_id"] == 1 for t in topics):
        topics.append({"topic_id": 1, "name": "General", "closed": False, "pinned": False})
    return topics


def authorized(client: TelegramClient) -> bool:
    client.connect()
    return bool(client.is_user_authorized())
