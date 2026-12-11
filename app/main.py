"""Веб-сервер FastAPI.

Запуск из корня проекта:
    uvicorn app.main:app --reload
и открыть http://127.0.0.1:8000

Для демонстрации можно подменить время: http://127.0.0.1:8000/?hour=23
"""
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from . import logic
from .services import speech

STATIC = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app):
    # модель Whisper грузится в фоне, сервер стартует сразу
    threading.Thread(target=speech.warmup, daemon=True).start()
    yield


app = FastAPI(title="Кухонный ассистент", lifespan=lifespan)


@app.middleware("http")
async def no_cache(request, call_next):
    # браузер каждый раз проверяет, не изменились ли файлы страницы (не нужно жать Ctrl+F5)
    response = await call_next(request)
    if not request.url.path.startswith(("/api/", "/generated/")):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/state")
def get_state():
    return logic.state()


@app.post("/api/profile")
def post_profile(data: dict):
    return logic.save_profile(data)


@app.get("/api/recommend/input")
def get_recommend_input(hour: float | None = None):
    result = logic.recommend_input(hour)
    if result is None:
        raise HTTPException(400, "Сначала заполните анкету")
    return result


@app.post("/api/query")
async def post_query(
    method: str = Form(...),
    text: str | None = Form(None),
    duration: float | None = Form(None),
    hour: float | None = Form(None),
    file: UploadFile | None = File(None),
):
    file_bytes = await file.read() if file is not None else None
    return logic.process_query(method, text, file_bytes, duration, hour)


@app.post("/api/answer")
def post_answer(data: dict):
    return logic.make_answer(data.get("query", ""), data["output_method"], data.get("dish"))


@app.post("/api/illustration")
def post_illustration(data: dict):
    # перерисовать картинку другим типом по просьбе пользователя
    return logic.redraw(data)


@app.post("/api/finish")
def post_finish(data: dict, hour: float | None = None):
    return logic.finish(data, hour)


@app.get("/api/history")
def get_history(chat_id: str):
    return logic.history(chat_id)


@app.get("/api/chats")
def get_chats():
    return logic.chats()


@app.post("/api/chats")
def post_chat():
    return logic.new_chat()


@app.delete("/api/chats/{chat_id}")
def delete_chat(chat_id: str):
    return logic.delete_chat(chat_id)


@app.get("/api/debug/systems")
def get_debug_systems():
    return logic.debug_systems()


@app.post("/api/debug/infer")
def post_debug_infer(data: dict):
    return logic.debug_infer(data["system"], data["values"])


@app.post("/api/reset")
def post_reset():
    return logic.reset()


# статика (index.html, debug.html, картинки) подключается последней
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
