"""Подготовка входов нечёткого вывода из профиля, истории и текущего времени."""
from datetime import datetime

EXPERIENCE_FROM_SURVEY = {"новичок": 15, "любитель": 50, "опытный": 85}
PRIOR_WEIGHT = 5          # сколько «виртуальных запросов» весит анкета
RECENT_VOICE = 5          # по скольким последним голосовым запросам считать уверенность


def current_hour(override=None):
    if override is not None:
        return float(override)
    now = datetime.now()
    return now.hour + now.minute / 60


def experience(profile, history):
    """Опыт из анкеты плюс 1 за каждый выполненный запрос (не больше 100)."""
    base = EXPERIENCE_FROM_SURVEY.get(profile.get("experience"), 50)
    return min(100, base + len(history))


def input_prior(profile):
    """Стартовые доли способов ввода из анкеты (в процентах)."""
    preferred = profile.get("preferred_input", "text")
    return {m: (60 if m == preferred else 20) for m in ("voice", "text", "photo")}


def output_prior(profile):
    """Стартовые доли способов вывода из анкеты (в процентах)."""
    preferred = profile.get("preferred_output", "text")
    return {m: (60 if m == preferred else 20) for m in ("text", "speech", "image")}


def blended_shares(prior, counts, n):
    """Доли с учётом анкеты: анкета весит как PRIOR_WEIGHT запросов.

    При n = 0 доли равны анкете, с ростом истории анкета вытесняется.
    """
    return {
        m: (prior[m] * PRIOR_WEIGHT + 100 * counts.get(m, 0)) / (PRIOR_WEIGHT + n)
        for m in prior
    }


def input_values(profile, history, hour=None):
    """Входы системы 1 (способ ввода)."""
    counts = {}
    for r in history:
        counts[r["input_method"]] = counts.get(r["input_method"], 0) + 1
    shares = blended_shares(input_prior(profile), counts, len(history))

    voice_conf = [r["confidence"] for r in history
                  if r["input_method"] == "voice" and r.get("confidence") is not None]
    voice_conf = voice_conf[-RECENT_VOICE:]

    return {
        "time": current_hour(hour),
        "experience": experience(profile, history),
        "share_voice": round(shares["voice"], 1),
        "share_text": round(shares["text"], 1),
        "share_photo": round(shares["photo"], 1),
        "voice_confidence": round(sum(voice_conf) / len(voice_conf), 3) if voice_conf else None,
        "last_input": history[-1]["input_method"] if history else None,
    }


def output_values(profile, history, input_method, confidence, hour=None):
    """Входы системы 2 (способ вывода)."""
    counts = {}
    for r in history:
        counts[r["output_method"]] = counts.get(r["output_method"], 0) + 1
    shares = blended_shares(output_prior(profile), counts, len(history))
    return {
        "time": current_hour(hour),
        "experience": experience(profile, history),
        "share_text": round(shares["text"], 1),
        "share_speech": round(shares["speech"], 1),
        "share_image": round(shares["image"], 1),
        "input_method": input_method,
        "confidence": confidence,          # None при текстовом вводе
        "last_output": history[-1]["output_method"] if history else None,
    }


def illustration_values(profile, history, complexity):
    """Входы системы 3 (вид картинки)."""
    image_answers = [r for r in history if r.get("output_method") == "image" and r.get("illustration")]
    share_steps = None                 # пока картинок не было, правила с привычкой пропускаются
    if image_answers:
        steps = sum(1 for r in image_answers if r["illustration"] == "steps")
        share_steps = round(100 * steps / len(image_answers), 1)
    return {
        "experience": experience(profile, history),
        "complexity": complexity,
        "share_steps": share_steps,
    }
