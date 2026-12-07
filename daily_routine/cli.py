from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from telethon import events
from telethon.errors import FloodWaitError
from telethon.tl.types import Channel, Message
from telethon.utils import get_peer_id

from . import telegram_client


ROOT = Path.cwd()
CONFIG = ROOT / "config.yaml"
ROUTINE_CONFIG = ROOT / "routineconfig.yaml"


def load_config() -> dict:
    if not CONFIG.exists():
        raise SystemExit("config.yaml is missing; copy config.example.yaml and configure it first")
    try:
        cfg = yaml.safe_load(CONFIG.read_text()) or {}
        if not isinstance(cfg, dict):
            raise ValueError("top level must be a mapping")
        ZoneInfo(cfg.get("timezone", "Europe/Moscow"))
        report = cfg.get("report", {})
        if not isinstance(report, dict) or not isinstance(report.get("categories", []), list):
            raise ValueError("report.categories must be a list")
        telegram = cfg.get("telegram") or {}
        if not isinstance(telegram, dict) or not isinstance(telegram.get("history_days", 7), int) or telegram.get("history_days", 7) < 0:
            raise ValueError("telegram.history_days must be a non-negative integer")
        if cfg.get("donation_url") and not str(cfg["donation_url"]).startswith(("https://", "http://")):
            raise ValueError("donation_url must be an http(s) URL or empty")
    except (yaml.YAMLError, ValueError, TypeError) as exc:
        raise SystemExit(f"Invalid config.yaml: {exc}") from exc
    return cfg


def configured_chat_ids(routine_name: str | None = None) -> list[int]:
    """Return the explicitly configured chat scope from routineconfig.yaml.

    The collector may retain messages from every dialog visible to the account, but
    agent exports are deliberately limited to this allow-list.  The reader accepts
    the existing list-based routine format as well as a mapping-based equivalent.
    """
    if not ROUTINE_CONFIG.is_file():
        raise SystemExit("routineconfig.yaml is missing; refusing to export messages from every chat")
    try:
        raw = yaml.safe_load(ROUTINE_CONFIG.read_text()) or {}
    except yaml.YAMLError as exc:
        raise SystemExit(f"Invalid routineconfig.yaml: {exc}") from exc
    routines = raw.get("Routines", raw.get("routines")) if isinstance(raw, dict) else None
    items: list[tuple[str, object]] = []
    if isinstance(routines, dict):
        items = list(routines.items())
    elif isinstance(routines, list):
        for item in routines:
            if isinstance(item, dict):
                items.extend(item.items())
    else:
        raise SystemExit("routineconfig.yaml must define Routines with one or more chat lists")

    chat_ids: list[int] = []
    found_routine = False
    for name, definition in items:
        if routine_name is not None and name != routine_name:
            continue
        found_routine = True
        entries = definition if isinstance(definition, list) else [definition]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            chats = entry.get("chats", [])
            if not isinstance(chats, list):
                raise SystemExit(f"routine {name!r} has a non-list chats value")
            for chat_id in chats:
                if not isinstance(chat_id, int):
                    raise SystemExit(f"routine {name!r} contains a non-integer chat ID")
                if chat_id not in chat_ids:
                    chat_ids.append(chat_id)
    if routine_name is not None and not found_routine:
        raise SystemExit(f"routine {routine_name!r} is not defined in routineconfig.yaml")
    if not chat_ids:
        raise SystemExit("routineconfig.yaml contains no configured chat IDs; refusing to export every chat")
    return chat_ids


def data_path(cfg: dict, *parts: str) -> Path:
    path = ROOT / cfg.get("data_dir", ".data")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    result = path.joinpath(*parts)
    result.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    return result


def db(cfg: dict) -> sqlite3.Connection:
    conn = sqlite3.connect(data_path(cfg, "state.sqlite3"), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS updates(update_id INTEGER PRIMARY KEY, kind TEXT NOT NULL, connection_id TEXT, chat_id INTEGER, message_id INTEGER, payload TEXT NOT NULL, collected_at TEXT NOT NULL, processed INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS dialogs(chat_id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT, type TEXT NOT NULL, is_forum INTEGER NOT NULL DEFAULT 0, topics TEXT NOT NULL DEFAULT '[]', synced_at TEXT, history_complete INTEGER NOT NULL DEFAULT 0, last_message_id INTEGER);
        CREATE TABLE IF NOT EXISTS messages(chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL, dialog_type TEXT NOT NULL, chat_name TEXT NOT NULL, username TEXT, topic_id INTEGER, topic_name TEXT, sender_id INTEGER, message_date TEXT, text TEXT, media_type TEXT, deleted INTEGER NOT NULL DEFAULT 0, payload TEXT NOT NULL DEFAULT '{}', collected_at TEXT NOT NULL, processed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(chat_id,message_id));
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, started_at TEXT, status TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY, connection_id TEXT, chat_id INTEGER, source_message_id INTEGER, text TEXT, status TEXT, sent_message_id INTEGER, created_at TEXT, topic_id INTEGER, topic_name TEXT);
    """)
    dialog_columns = {row[1] for row in conn.execute("PRAGMA table_info(dialogs)")}
    if "history_complete" not in dialog_columns:
        conn.execute("ALTER TABLE dialogs ADD COLUMN history_complete INTEGER NOT NULL DEFAULT 0")
    draft_columns = {row[1] for row in conn.execute("PRAGMA table_info(drafts)")}
    if "topic_id" not in draft_columns:
        conn.execute("ALTER TABLE drafts ADD COLUMN topic_id INTEGER")
    if "topic_name" not in draft_columns:
        conn.execute("ALTER TABLE drafts ADD COLUMN topic_name TEXT")
    migrate_legacy(conn)
    conn.commit()
    return conn


def migrate_legacy(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT 1 FROM meta WHERE key='business_to_account_migrated'").fetchone():
        return
    rows = conn.execute("SELECT update_id,kind,chat_id,payload,collected_at,processed FROM updates WHERE kind IN ('business_message','edited_business_message') ORDER BY update_id").fetchall()
    for row in rows:
        try:
            raw = json.loads(row["payload"])
            msg = raw.get("business_message") or raw.get("edited_business_message") or {}
            chat = msg.get("chat", {})
            if chat.get("id") is None or msg.get("message_id") is None:
                continue
            name = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or chat.get("username") or str(chat["id"])
            conn.execute("""INSERT OR IGNORE INTO messages(chat_id,message_id,dialog_type,chat_name,username,sender_id,message_date,text,payload,collected_at,processed)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (chat["id"], msg["message_id"], chat.get("type", "private"), name, chat.get("username"),
                (msg.get("from") or {}).get("id"), datetime.fromtimestamp(msg["date"], timezone.utc).isoformat() if msg.get("date") else None,
                msg.get("text") or msg.get("caption"), json.dumps({"legacy_business": True, "message_id": msg["message_id"]}), row["collected_at"], row["processed"]))
        except (ValueError, TypeError, KeyError):
            continue
    conn.execute("UPDATE drafts SET status='legacy_unavailable' WHERE connection_id IS NOT NULL AND status IN ('pending','approved')")
    conn.execute("INSERT INTO meta(key,value) VALUES ('business_to_account_migrated',?)", (datetime.now(timezone.utc).isoformat(),))


def connected_client(cfg: dict):
    client = telegram_client.make_client(cfg)
    try:
        client.connect()
        if not client.is_user_authorized():
            client.disconnect()
            raise SystemExit("No authorized Telegram account session. Run `routine login` in a local terminal first.")
        return client
    except Exception:
        client.disconnect()
        raise


def status(_args) -> None:
    cfg = load_config()
    conn = db(cfg)
    count = conn.execute("SELECT count(*) FROM messages").fetchone()[0]
    pending = conn.execute("SELECT count(*) FROM messages WHERE processed=0").fetchone()[0]
    heartbeat = conn.execute("SELECT value FROM meta WHERE key='collector_heartbeat'").fetchone()
    unmapped_deletions = conn.execute("SELECT value FROM meta WHERE key='unmapped_deletions'").fetchone()
    dialogs = conn.execute("SELECT count(*) FROM dialogs").fetchone()[0]
    conn.close()
    lock = telegram_client.acquire_session_lock(cfg)
    if lock is None:
        print(json.dumps({"account": "authorized session in use by collector", "authorized": True,
                          "dialogs": dialogs, "stored_messages": count, "pending_messages": pending,
                          "collector_heartbeat": heartbeat[0] if heartbeat else None,
                          "unmapped_deletions": int(unmapped_deletions[0]) if unmapped_deletions else 0}, ensure_ascii=False, indent=2))
        return
    try:
        client = connected_client(cfg)
    except SystemExit as exc:
        lock.release()
        print(json.dumps({"account": None, "authorized": False, "dialogs": dialogs, "stored_messages": count,
                          "pending_messages": pending, "collector_heartbeat": heartbeat[0] if heartbeat else None,
                          "unmapped_deletions": int(unmapped_deletions[0]) if unmapped_deletions else 0,
                          "detail": str(exc)}, ensure_ascii=False, indent=2))
        return
    try:
        me = client.get_me()
        print(json.dumps({"account": {"user_id": me.id, "name": telegram_client.chat_name(me), "username": me.username},
                          "authorized": True, "dialogs": dialogs, "stored_messages": count, "pending_messages": pending,
                          "collector_heartbeat": heartbeat[0] if heartbeat else None,
                          "unmapped_deletions": int(unmapped_deletions[0]) if unmapped_deletions else 0}, ensure_ascii=False, indent=2))
    finally:
        client.disconnect()
        lock.release()


def login(_args) -> None:
    cfg = load_config()
    account = telegram_client.login(cfg)
    print(json.dumps({"authorized": True, "account": account, "session_path": str(telegram_client.session_path(cfg).with_suffix(".session"))}, ensure_ascii=False, indent=2))


def logout(_args) -> None:
    telegram_client.logout(load_config())
    print("Local Telegram account session removed. Confirm/revoke sessions in Telegram settings if needed.")


def save_dialog(conn: sqlite3.Connection, entity: object, topics: list[dict] | None = None) -> dict:
    chat_id = get_peer_id(entity)
    name = telegram_client.chat_name(entity)
    kind = telegram_client.chat_type(entity)
    username = getattr(entity, "username", None)
    topic_values = topics or []
    is_forum = bool(isinstance(entity, Channel) and entity.forum)
    conn.execute("""INSERT INTO dialogs(chat_id,name,username,type,is_forum,topics,synced_at,last_message_id)
        VALUES(?,?,?,?,?,?,NULL,NULL) ON CONFLICT(chat_id) DO UPDATE SET name=excluded.name,username=excluded.username,type=excluded.type,is_forum=excluded.is_forum,topics=excluded.topics""",
        (chat_id, name, username, kind, int(is_forum), json.dumps(topic_values, ensure_ascii=False)))
    return {"chat_id": chat_id, "name": name, "username": username, "type": kind, "is_forum": is_forum, "topics": topic_values}


def enumerate_dialogs(client, conn: sqlite3.Connection) -> list[dict]:
    result = []
    for dialog in client.iter_dialogs():
        entity = dialog.entity
        topics = telegram_client.forum_topics(client, entity) if isinstance(entity, Channel) and entity.forum else []
        item = save_dialog(conn, entity, topics)
        item["unread_count"] = int(getattr(dialog, "unread_count", 0) or 0)
        item["last_message_date"] = dialog.date.isoformat() if getattr(dialog, "date", None) else None
        result.append(item)
    conn.commit()
    return result


def chats(_args) -> None:
    cfg = load_config(); conn = db(cfg)
    lock = telegram_client.acquire_session_lock(cfg)
    if lock is None:
        result = [{"chat_id": r["chat_id"], "name": r["name"], "username": r["username"], "type": r["type"],
                   "is_forum": bool(r["is_forum"]), "topics": json.loads(r["topics"] or "[]"), "last_message_id": r["last_message_id"]}
                  for r in conn.execute("SELECT chat_id,name,username,type,is_forum,topics,last_message_id FROM dialogs ORDER BY name COLLATE NOCASE")]
        conn.close()
        print(json.dumps({"source": "local collector inventory", "coverage": "dialogs found by the running collector; Secret Chats are not available", "chats": result}, ensure_ascii=False, indent=2))
        return
    try:
        client = connected_client(cfg)
    except BaseException:
        lock.release(); conn.close(); raise
    try:
        result = enumerate_dialogs(client, conn)
    finally:
        client.disconnect(); lock.release(); conn.close()
    print(json.dumps({"source": "authorized Telegram account cloud dialogs", "coverage": "dialogs visible to this account session; Secret Chats are not available", "chats": result}, ensure_ascii=False, indent=2))


def topic_data(conn: sqlite3.Connection, chat_id: int, message: Message) -> tuple[int | None, str | None]:
    row = conn.execute("SELECT is_forum,topics FROM dialogs WHERE chat_id=?", (chat_id,)).fetchone()
    if not row or not row["is_forum"]:
        return None, None
    reply = getattr(message, "reply_to", None)
    topic_id = getattr(message, "reply_to_top_id", None)
    if topic_id is None and reply is not None:
        topic_id = getattr(reply, "reply_to_top_id", None)
        if topic_id is None and getattr(reply, "forum_topic", False):
            topic_id = getattr(reply, "reply_to_msg_id", None)
    if topic_id is None:
        topic_id = 1
    topics = json.loads(row["topics"] or "[]")
    name = next((t["name"] for t in topics if t["topic_id"] == topic_id), "General" if topic_id == 1 else None)
    return int(topic_id), name


def persist_message(conn: sqlite3.Connection, entity: object, message: Message, deleted: bool = False) -> None:
    chat_id = get_peer_id(entity)
    existing = conn.execute("SELECT type,name,username,is_forum,topics FROM dialogs WHERE chat_id=?", (chat_id,)).fetchone()
    info = save_dialog(conn, entity, json.loads(existing["topics"]) if existing else [])
    topic_id, topic_name = topic_data(conn, chat_id, message)
    action = getattr(message, "action", None)
    created_topic_name = getattr(action, "title", None)
    if info["is_forum"] and created_topic_name and type(action).__name__ == "MessageActionTopicCreate":
        topic_id, topic_name = message.id, created_topic_name
        topics = json.loads(conn.execute("SELECT topics FROM dialogs WHERE chat_id=?", (chat_id,)).fetchone()[0] or "[]")
        topics = [t for t in topics if t.get("topic_id") != topic_id]
        topics.append({"topic_id": topic_id, "name": topic_name, "closed": False, "pinned": False})
        conn.execute("UPDATE dialogs SET topics=? WHERE chat_id=?", (json.dumps(topics, ensure_ascii=False), chat_id))
    media_type = type(message.media).__name__ if message.media else None
    message_date = message.date.astimezone(timezone.utc).isoformat() if message.date else None
    details = {"message_id": message.id, "chat_id": chat_id, "media_type": media_type,
               "reply_to": getattr(message, "reply_to_msg_id", None)}
    conn.execute("""INSERT INTO messages(chat_id,message_id,dialog_type,chat_name,username,topic_id,topic_name,sender_id,message_date,text,media_type,deleted,payload,collected_at,processed)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)
        ON CONFLICT(chat_id,message_id) DO UPDATE SET dialog_type=excluded.dialog_type,chat_name=excluded.chat_name,username=excluded.username,
        topic_id=excluded.topic_id,topic_name=excluded.topic_name,sender_id=excluded.sender_id,message_date=excluded.message_date,
        text=excluded.text,media_type=excluded.media_type,deleted=excluded.deleted,payload=excluded.payload,collected_at=excluded.collected_at,processed=0""",
        (chat_id, message.id, info["type"], info["name"], info["username"], topic_id, topic_name,
         getattr(message, "sender_id", None), message_date, None if deleted else (message.raw_text or None),
         media_type, int(deleted), json.dumps(details), datetime.now(timezone.utc).isoformat()))
    conn.execute("UPDATE dialogs SET last_message_id=max(coalesce(last_message_id,0),?),synced_at=? WHERE chat_id=?",
                 (message.id, datetime.now(timezone.utc).isoformat(), chat_id))


def initial_sync(client, conn: sqlite3.Connection, cfg: dict) -> None:
    days = int(cfg.get("telegram", {}).get("history_days", 7))
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    dialogs = list(client.iter_dialogs())
    for dialog in dialogs:
        entity = dialog.entity
        topics = telegram_client.forum_topics(client, entity) if isinstance(entity, Channel) and entity.forum else []
        info = save_dialog(conn, entity, topics)
        saved = conn.execute("SELECT history_complete,last_message_id FROM dialogs WHERE chat_id=?", (info["chat_id"],)).fetchone()
        history_complete, cursor = saved["history_complete"], saved["last_message_id"] or 0
        try:
            if history_complete:
                iterator = client.iter_messages(entity, min_id=cursor, reverse=True)
            else:
                iterator = client.iter_messages(entity, offset_date=cutoff, reverse=True) if cutoff else iter(())
            for message in iterator:
                persist_message(conn, entity, message)
                conn.commit()
            conn.execute("UPDATE dialogs SET synced_at=?,history_complete=1 WHERE chat_id=?", (datetime.now(timezone.utc).isoformat(), info["chat_id"]))
            conn.commit()
        except FloodWaitError as exc:
            conn.commit()
            print(f"Telegram requested a {exc.seconds}-second wait; sync paused at {info['name']}. Re-run collection to resume.", file=sys.stderr)
            raise


def collect(_args) -> None:
    cfg = load_config(); conn = db(cfg)
    lock = telegram_client.acquire_session_lock(cfg)
    if lock is None:
        conn.close(); raise SystemExit("The Telegram account session is already in use by another command or collector.")
    try:
        client = connected_client(cfg)
    except BaseException:
        lock.release(); conn.close(); raise
    try:
        async def new_or_edit(event):
            entity = await event.get_chat()
            persist_message(conn, entity, event.message)
            conn.commit()

        async def deleted(event):
            chat_id = getattr(event, "chat_id", None)
            for message_id in event.deleted_ids:
                if chat_id is None:
                    candidates = conn.execute("SELECT chat_id FROM messages WHERE message_id=?", (message_id,)).fetchall()
                    if len(candidates) != 1:
                        conn.execute("INSERT INTO meta(key,value) VALUES ('unmapped_deletions','1') ON CONFLICT(key) DO UPDATE SET value=CAST(value AS INTEGER)+1")
                        continue
                    target_chat = candidates[0]["chat_id"]
                else:
                    target_chat = chat_id
                conn.execute("UPDATE messages SET text=NULL,deleted=1,processed=0,collected_at=? WHERE chat_id=? AND message_id=?",
                             (datetime.now(timezone.utc).isoformat(), target_chat, message_id))
            conn.commit()

        client.add_event_handler(new_or_edit, events.NewMessage())
        client.add_event_handler(new_or_edit, events.MessageEdited())
        client.add_event_handler(deleted, events.MessageDeleted())
        print("Syncing dialog inventory and initial history…", flush=True)
        initial_sync(client, conn, cfg)
        conn.execute("INSERT INTO meta(key,value) VALUES ('collector_heartbeat',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (datetime.now(timezone.utc).isoformat(),)); conn.commit()

        async def send_queue():
            queued = conn.execute("SELECT id,chat_id,source_message_id,text FROM drafts WHERE status='queued' ORDER BY created_at").fetchall()
            for draft in queued:
                claimed = conn.execute("UPDATE drafts SET status='sending' WHERE id=? AND status='queued'", (draft["id"],))
                conn.commit()
                if claimed.rowcount != 1:
                    continue
                try:
                    entity = await client.get_entity(draft["chat_id"])
                    result = await client.send_message(entity, draft["text"], reply_to=draft["source_message_id"])
                    conn.execute("UPDATE drafts SET status='sent',sent_message_id=? WHERE id=? AND status='sending'", (result.id, draft["id"]))
                except Exception:
                    conn.execute("UPDATE drafts SET status='uncertain' WHERE id=? AND status='sending'", (draft["id"],))
                conn.commit()

        async def heartbeat():
            while True:
                conn.execute("INSERT INTO meta(key,value) VALUES ('collector_heartbeat',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (datetime.now(timezone.utc).isoformat(),))
                conn.commit()
                await send_queue()
                await asyncio.sleep(5)

        client.loop.create_task(heartbeat())
        print("Telegram account collector running. Stop with Ctrl-C.", flush=True)
        client.run_until_disconnected()
    except KeyboardInterrupt:
        print("Collector stopped; saved messages remain queued.")
    except FloodWaitError as exc:
        raise SystemExit(f"Telegram rate limit requires waiting {exc.seconds} seconds before retrying") from exc
    finally:
        client.disconnect(); telegram_client.protect_session(cfg); lock.release(); conn.close()


def pending(args) -> None:
    cfg = load_config(); conn = db(cfg)
    chat_ids = configured_chat_ids(args.routine)
    placeholders = ",".join("?" for _ in chat_ids)
    rows = [dict(row) for row in conn.execute(
        f"SELECT chat_id,message_id,dialog_type,chat_name,username,topic_id,topic_name,sender_id,message_date,text,media_type,deleted,payload,collected_at FROM messages WHERE processed=0 AND chat_id IN ({placeholders}) ORDER BY message_date,chat_id,message_id",
        chat_ids,
    )]
    path = data_path(cfg, "bundles", f"pending-{uuid.uuid4().hex[:8]}.json")
    path.write_text(json.dumps({"routine": args.routine, "chat_ids": chat_ids, "messages": rows}, ensure_ascii=False, indent=2))
    try:
        path.chmod(0o600)
    except OSError:
        pass
    conn.close(); print(path)


def import_output(args) -> None:
    cfg = load_config(); conn = db(cfg)
    bundle = json.loads(Path(args.bundle).read_text()); output = json.loads(Path(args.output).read_text())
    run_id = Path(args.bundle).stem
    reports = data_path(cfg, "reports"); reports.mkdir(parents=True, exist_ok=True, mode=0o700)
    md_path = reports / f"{run_id}.md"; json_path = reports / f"{run_id}.json"
    md_path.write_text(output.get("markdown", ""))
    json_path.write_text(json.dumps(output.get("report", {}), ensure_ascii=False, indent=2))
    for draft in output.get("drafts", []):
        conn.execute("""INSERT OR IGNORE INTO drafts(id,connection_id,chat_id,source_message_id,text,status,sent_message_id,created_at,topic_id,topic_name)
            VALUES(?,?,?,?,?,'pending',NULL,?,?,?)""",
            (str(draft.get("id") or uuid.uuid4()), None, draft["chat_id"], draft["source_message_id"], draft["text"],
             datetime.now(timezone.utc).isoformat(), draft.get("topic_id"), draft.get("topic_name")))
    for message in bundle.get("messages", []):
        conn.execute("UPDATE messages SET processed=1 WHERE chat_id=? AND message_id=?", (message["chat_id"], message["message_id"]))
    conn.execute("INSERT INTO runs VALUES (?,?,?,?)", (run_id, datetime.now(timezone.utc).isoformat(), "complete", str(md_path)))
    conn.commit(); conn.close(); print(md_path)


def drafts(_args) -> None:
    conn = db(load_config())
    rows = [dict(r) for r in conn.execute("SELECT id,connection_id,chat_id,source_message_id,topic_id,topic_name,text,status,sent_message_id,created_at FROM drafts ORDER BY created_at")]
    conn.close(); print(json.dumps(rows, ensure_ascii=False, indent=2))


def reports(_args) -> None:
    folder = data_path(load_config(), "reports")
    print(json.dumps([{"path": str(p), "modified": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()}
                      for p in sorted(folder.glob("*.md"), reverse=True)], indent=2))


def draft_action(args) -> None:
    conn = db(load_config()); row = conn.execute("SELECT status FROM drafts WHERE id=?", (args.id,)).fetchone()
    if not row:
        conn.close(); raise SystemExit("Draft not found")
    if args.action == "approve" and row["status"] == "pending":
        conn.execute("UPDATE drafts SET status='approved' WHERE id=? AND status='pending'", (args.id,))
    elif args.action == "reject" and row["status"] in ("pending", "approved", "queued"):
        conn.execute("UPDATE drafts SET status='rejected' WHERE id=?", (args.id,))
    elif args.action == "edit" and row["status"] == "pending" and args.text:
        conn.execute("UPDATE drafts SET text=? WHERE id=?", (args.text, args.id))
    else:
        conn.close(); raise SystemExit("Draft action is not valid for its current state")
    conn.commit(); conn.close(); print(f"Draft {args.id}: {args.action}")


def send(args) -> None:
    cfg = load_config(); conn = db(cfg)
    row = conn.execute("SELECT * FROM drafts WHERE id=? AND status='approved'", (args.id,)).fetchone()
    if not row:
        conn.close(); raise SystemExit("Only an explicitly approved draft can be sent")
    if row["connection_id"]:
        conn.close(); raise SystemExit("This is a legacy Business Bot draft and cannot be sent by the user-account client")
    lock = telegram_client.acquire_session_lock(cfg)
    if lock is None:
        queued = conn.execute("UPDATE drafts SET status='queued' WHERE id=? AND status='approved'", (args.id,))
        conn.commit(); conn.close()
        if queued.rowcount == 1:
            print(json.dumps({"id": args.id, "status": "queued", "detail": "The running collector will send it."}))
            return
        raise SystemExit("Draft is no longer approved")
    claimed = conn.execute("UPDATE drafts SET status='sending' WHERE id=? AND status='approved'", (args.id,)); conn.commit()
    if claimed.rowcount != 1:
        conn.close(); lock.release(); raise SystemExit("Draft is already in progress; refusing duplicate send")
    try:
        client = connected_client(cfg)
    except BaseException:
        conn.execute("UPDATE drafts SET status='approved' WHERE id=? AND status='sending'", (args.id,)); conn.commit()
        conn.close(); lock.release(); raise
    try:
        entity = client.get_entity(row["chat_id"])
        result = client.send_message(entity, row["text"], reply_to=row["source_message_id"])
        conn.execute("UPDATE drafts SET status='sent',sent_message_id=? WHERE id=? AND status='sending'", (result.id, args.id)); conn.commit()
        print(json.dumps({"id": args.id, "status": "sent", "telegram_message_id": result.id}))
    except Exception:
        conn.execute("UPDATE drafts SET status='uncertain' WHERE id=? AND status='sending'", (args.id,)); conn.commit()
        raise
    finally:
        client.disconnect(); telegram_client.protect_session(cfg); lock.release(); conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="routine")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="show account-session and local collection status")
    sub.add_parser("login", help="authorize this machine using your Telegram account")
    sub.add_parser("logout", help="remove the local Telegram account session")
    sub.add_parser("collect", help="sync recent history and continuously collect all accessible cloud dialogs")
    sub.add_parser("chats", help="list accessible private chats, groups, channels, and forum topics")
    pending_parser = sub.add_parser("pending", help="export unprocessed messages from configured routine chats")
    pending_parser.add_argument("--routine", help="limit export to one routine name from routineconfig.yaml")
    imp = sub.add_parser("import-output"); imp.add_argument("bundle"); imp.add_argument("output")
    sub.add_parser("drafts")
    sub.add_parser("reports")
    action = sub.add_parser("draft"); action.add_argument("action", choices=["approve", "reject", "edit"]); action.add_argument("id"); action.add_argument("--text")
    sub.add_parser("send", help="send one specifically approved draft").add_argument("id")
    args = parser.parse_args()
    try:
        {"status": status, "login": login, "logout": logout, "collect": collect, "chats": chats,
         "pending": pending, "import-output": import_output, "drafts": drafts, "reports": reports,
         "draft": draft_action, "send": send}[args.command](args)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
