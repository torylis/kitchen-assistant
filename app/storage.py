"""Хранилище профиля, чатов и истории в базе данных (SQLAlchemy).

Какая база используется, задаёт строка DATABASE_URL в .env:
  PostgreSQL в Docker:  postgresql+psycopg://kitchen:kitchen@localhost:5433/kitchen
  если строки нет:      файл SQLite data/kitchen.db (работает без сервера)
Остальной код обращается только к функциям ниже и не знает, какая база внизу.

Таблицы:
  profile  одна строка с ответами анкеты
  chats    чаты (id, название, дата создания)
  history  запросы, у каждого есть chat_id; при удалении чата удаляются и его запросы
"""
import json
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import (DateTime, Float, ForeignKey, Integer, String,
                        Text, create_engine, delete, func, inspect, select, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from . import config  # загружает .env

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
NEW_CHAT_TITLE = "Новый чат"


class Base(DeclarativeBase):
    pass


class Profile(Base):
    __tablename__ = "profile"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)        # всегда 1
    experience: Mapped[str] = mapped_column(String(20))
    preferred_input: Mapped[str] = mapped_column(String(10))
    preferred_output: Mapped[str] = mapped_column(String(10), default="text")
    font_size: Mapped[str] = mapped_column(String(20))


class Chat(Base):
    __tablename__ = "chats"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    created: Mapped[datetime] = mapped_column(DateTime)


class Record(Base):
    __tablename__ = "history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[str] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    time: Mapped[datetime] = mapped_column(DateTime)
    input_method: Mapped[str] = mapped_column(String(10))
    query: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommended_input: Mapped[str | None] = mapped_column(String(10), nullable=True)
    recommended_output: Mapped[str | None] = mapped_column(String(10), nullable=True)
    output_method: Mapped[str | None] = mapped_column(String(10), nullable=True)
    answer: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    images: Mapped[str | None] = mapped_column(Text, nullable=True)          # JSON: картинки шагов
    illustration: Mapped[str | None] = mapped_column(String(10), nullable=True)  # dish / steps


# ---------- подключение ----------

def _url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return url
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DATA_DIR / 'kitchen.db'}"


_engine = None
_lock = threading.Lock()


def engine():
    """Создать подключение и таблицы при первом обращении."""
    global _engine
    with _lock:
        if _engine is None:
            url = _url()
            # PostgreSQL: не ждать вечно, если база не отвечает
            args = {"connect_timeout": 5} if url.startswith("postgresql") else {}
            eng = create_engine(url, pool_pre_ping=True, connect_args=args)
            Base.metadata.create_all(eng)
            _upgrade_tables(eng)
            _engine = eng          # запоминаем только после успешной подготовки таблиц
    return _engine


def _upgrade_tables(eng):
    """Привести таблицы, созданные прежней версией, к текущему виду.

    history: столбцы для картинок шагов.
    profile: вопрос «нужна ли озвучка» заменён на «как удобнее получать ответы».
    """
    insp = inspect(eng)
    hist = {c["name"] for c in insp.get_columns("history")}
    prof = {c["name"] for c in insp.get_columns("profile")}
    if {"images", "illustration"} <= hist and "preferred_output" in prof and "needs_speech" not in prof:
        return
    with eng.begin() as conn:
        if eng.dialect.name == "postgresql":
            # если таблицу держит другое подключение, ошибка через 5 секунд вместо вечного ожидания
            conn.execute(text("SET LOCAL lock_timeout = '5s'"))
        if "images" not in hist:
            conn.execute(text("ALTER TABLE history ADD COLUMN images TEXT"))
        if "illustration" not in hist:
            conn.execute(text("ALTER TABLE history ADD COLUMN illustration VARCHAR(10)"))
        if "preferred_output" not in prof:
            conn.execute(text("ALTER TABLE profile ADD COLUMN preferred_output VARCHAR(10)"))
        if "needs_speech" in prof:
            # прежний ответ «озвучка нужна» становится выбором «озвучкой»
            conn.execute(text("UPDATE profile SET preferred_output = "
                              "CASE WHEN needs_speech THEN 'speech' ELSE 'text' END"))
            conn.execute(text("ALTER TABLE profile DROP COLUMN needs_speech"))


def _now():
    return datetime.now().replace(microsecond=0)


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else ""


def _parse(s):
    try:
        return datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return _now()


def _record_dict(r: Record) -> dict:
    return {
        "time": _iso(r.time), "chat_id": r.chat_id, "input_method": r.input_method,
        "query": r.query, "confidence": r.confidence,
        "recommended_input": r.recommended_input, "recommended_output": r.recommended_output,
        "output_method": r.output_method, "answer": r.answer, "image_url": r.image_url,
        "images": json.loads(r.images) if r.images else None, "illustration": r.illustration,
    }


# ---------- профиль ----------

def get_profile():
    with Session(engine()) as s:
        p = s.get(Profile, 1)
        if p is None:
            return None
        return {"experience": p.experience, "preferred_input": p.preferred_input,
                "preferred_output": p.preferred_output or "text", "font_size": p.font_size}


def save_profile(profile: dict):
    with Session(engine()) as s:
        p = s.get(Profile, 1) or Profile(id=1)
        p.experience = profile["experience"]
        p.preferred_input = profile["preferred_input"]
        p.preferred_output = profile["preferred_output"]
        p.font_size = profile["font_size"]
        s.add(p)
        s.commit()


# ---------- чаты ----------

def list_chats():
    """Чаты: сначала пустые (без запросов), потом по времени последнего запроса."""
    with Session(engine()) as s:
        last = dict(s.execute(select(Record.chat_id, func.max(Record.time)).group_by(Record.chat_id)).all())
        chats = [{"id": c.id, "title": c.title, "created": _iso(c.created),
                  "updated": _iso(last.get(c.id) or c.created)}
                 for c in s.scalars(select(Chat))]
    chats.sort(key=lambda c: c["updated"], reverse=True)
    return [c for c in chats if c["id"] not in last] + [c for c in chats if c["id"] in last]


def create_chat():
    with Session(engine()) as s:
        chat = Chat(id=uuid.uuid4().hex, title=NEW_CHAT_TITLE, created=_now())
        s.add(chat)
        s.commit()
        return {"id": chat.id, "title": chat.title, "created": _iso(chat.created)}


def delete_chat(chat_id: str):
    """Удаляет чат вместе с его запросами (они больше не учитываются в рекомендациях)."""
    with Session(engine()) as s:
        s.execute(delete(Record).where(Record.chat_id == chat_id))   # явно, на случай SQLite
        s.execute(delete(Chat).where(Chat.id == chat_id))
        s.commit()


# ---------- история ----------

def get_history(chat_id=None):
    """Все запросы (для нечёткого вывода) или запросы одного чата (для ленты)."""
    with Session(engine()) as s:
        q = select(Record).order_by(Record.time, Record.id)
        if chat_id is not None:
            q = q.where(Record.chat_id == chat_id)
        return [_record_dict(r) for r in s.scalars(q)]


def add_record(record: dict) -> int:
    """Записать запрос и вернуть номер записи."""
    with Session(engine()) as s:
        cid = record.get("chat_id")
        chat = s.get(Chat, cid) if cid else None
        if chat is None:                                   # чат удалили, пока шёл запрос
            chat = Chat(id=cid or uuid.uuid4().hex, title=NEW_CHAT_TITLE, created=_now())
            s.add(chat)
        rec = Record(
            chat_id=chat.id, time=_parse(record.get("time")), input_method=record["input_method"],
            query=record.get("query") or "", confidence=record.get("confidence"),
            recommended_input=record.get("recommended_input"), recommended_output=record.get("recommended_output"),
            output_method=record.get("output_method"), answer=record.get("answer") or "",
            image_url=record.get("image_url"),
            images=json.dumps(record["images"], ensure_ascii=False) if record.get("images") else None,
            illustration=record.get("illustration"),
        )
        s.add(rec)
        # первый запрос в чате становится его названием
        if chat.title == NEW_CHAT_TITLE:
            q = (record.get("query") or "").strip()
            chat.title = (q[:40] + "…") if len(q) > 40 else (q or NEW_CHAT_TITLE)
        s.commit()
        return rec.id


def update_illustration(record_id: int, image_url, images, illustration):
    """Заменить картинку в записи, когда пользователь попросил другой тип."""
    with Session(engine()) as s:
        rec = s.get(Record, int(record_id))
        if rec is None:
            return
        rec.image_url = image_url
        rec.images = json.dumps(images, ensure_ascii=False) if images else None
        rec.illustration = illustration
        s.commit()


def reset():
    with Session(engine()) as s:
        s.execute(delete(Record))
        s.execute(delete(Chat))
        s.execute(delete(Profile))
        s.commit()
