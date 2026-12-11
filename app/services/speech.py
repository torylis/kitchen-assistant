"""Распознавание речи через Whisper на своём компьютере (библиотека faster-whisper).

Запись из браузера (webm) распознаётся локально, никуда не отправляется
и нигде не сохраняется. Модель загружается один раз при старте сервера.

Уверенность (число от 0 до 1) Whisper напрямую не выдаёт. Считаем её так:
для каждого фрагмента речи берём exp(avg_logprob), то есть среднюю вероятность
распознанных слов, и умножаем на (1 - no_speech_prob), вероятность того,
что это вообще речь. Потом усредняем по фрагментам с учётом их длины.
Это эвристика: границы классов «низкая / средняя / высокая» подобраны на глаз.

Настройки в .env:
  WHISPER_MODEL   tiny, base, small, medium (по умолчанию base)
  SPEECH_ENGINE   whisper или stub (stub: заглушка без распознавания)
"""
import io
import logging
import math
import os
import threading

from .. import config  # загружает .env

log = logging.getLogger(__name__)

MODEL_NAME = os.environ.get("WHISPER_MODEL", "base")
ENGINE = os.environ.get("SPEECH_ENGINE", "whisper")
# подсказка модели: кулинарные слова распознаются лучше
HINT = "Кухня, рецепт, что приготовить из курицы, риса, картошки, яиц, макарон, овощей."

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            log.warning("Загружаю модель Whisper «%s» (первый раз она скачается)…", MODEL_NAME)
            _model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
            log.warning("Модель Whisper загружена")
    return _model


def warmup():
    """Загрузить модель заранее, чтобы первый голосовой запрос не ждал."""
    if ENGINE != "whisper":
        return
    try:
        _get_model()
    except Exception as e:                  # не установлена библиотека или нет интернета
        log.warning("Whisper недоступен, будет заглушка: %s", e)


def _stub(duration_sec):
    """Заглушка: короткая запись считается неразборчивой."""
    if duration_sec is not None and duration_sec < 1.0:
        return "", 0.2
    return "что приготовить из курицы и риса", 0.85


def _confidence(segments) -> float:
    total = sum(max(s.end - s.start, 0.01) for s in segments)
    score = sum(math.exp(s.avg_logprob) * (1 - s.no_speech_prob) * max(s.end - s.start, 0.01)
                for s in segments)
    return max(0.0, min(1.0, score / total))


def recognize(audio: bytes, duration_sec: float | None = None) -> tuple[str, float]:
    """Аудио -> (текст, уверенность 0..1)."""
    if ENGINE != "whisper":
        return _stub(duration_sec)
    try:
        model = _get_model()
        segments, _info = model.transcribe(
            io.BytesIO(audio),             # запись остаётся в памяти, на диск не пишется
            language="ru",
            beam_size=5,
            vad_filter=True,               # отрезать тишину, чтобы не «услышать» лишнего
            initial_prompt=HINT,
        )
        segments = list(segments)          # распознавание идёт здесь
    except Exception as e:
        log.warning("Распознавание речи не удалось, заглушка: %s", e)
        return _stub(duration_sec)

    text = " ".join(s.text.strip() for s in segments).strip()
    if not text:
        return "", 0.1                     # речи не нашлось: попросим повторить
    return text, round(_confidence(segments), 3)
