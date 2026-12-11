"""Лингвистические переменные трёх систем.

Числа в трапециях взяты из docs/rules.md. Это экспертные значения,
их можно подстраивать.
"""
from .membership import trapezoid


class FuzzyVariable:
    """Числовая переменная с нечёткими классами.

    Класс может состоять из нескольких трапеций (как «ночь», которая
    переходит через полночь). Тогда степень берётся максимальной.
    """

    kind = "fuzzy"

    def __init__(self, name, label, universe, terms, unit=""):
        self.name = name            # имя в коде, например "time"
        self.label = label          # подпись для человека
        self.universe = universe    # (минимум, максимум)
        self.terms = terms          # {"утро": [(a, b, c, d)], ...}
        self.unit = unit

    def fuzzify(self, x):
        """Число -> степени по всем классам."""
        return {
            term: max(trapezoid(x, *t) for t in traps)
            for term, traps in self.terms.items()
        }


class CrispVariable:
    """Чёткая переменная: значение либо совпало с вариантом (1), либо нет (0)."""

    kind = "crisp"

    def __init__(self, name, label, options):
        self.name = name
        self.label = label
        self.options = options      # {"voice": "голос", ...}

    def fuzzify(self, value):
        return {opt: 1.0 if opt == value else 0.0 for opt in self.options}


# ---------- общие шаблоны классов ----------

SHARE_TERMS = {
    "редко": [(0, 0, 15, 35)],
    "иногда": [(20, 40, 60, 80)],
    "часто": [(60, 80, 100, 100)],
}

CONFIDENCE_TERMS = {
    "низкая": [(0, 0, 0.3, 0.5)],
    "средняя": [(0.3, 0.5, 0.6, 0.8)],
    "высокая": [(0.6, 0.8, 1, 1)],
}

TIME = FuzzyVariable(
    "time", "Время суток", (0, 24),
    {
        "утро": [(5, 7, 10, 12)],
        "день": [(10, 12, 16, 18)],
        "вечер": [(16, 18, 21, 23)],
        # ночь переходит через полночь, поэтому две трапеции
        "ночь": [(21, 23, 24, 24), (0, 0, 5, 7)],
    },
    unit="ч",
)

EXPERIENCE = FuzzyVariable(
    "experience", "Опыт", (0, 100),
    {
        "новичок": [(0, 0, 20, 50)],
        "любитель": [(25, 45, 55, 75)],
        "опытный": [(50, 80, 100, 100)],
    },
)


def share(name, label):
    return FuzzyVariable(name, label, (0, 100), SHARE_TERMS, unit="%")


def confidence(name, label):
    return FuzzyVariable(name, label, (0, 1), CONFIDENCE_TERMS)


INPUT_METHODS = {"voice": "голос", "text": "текст", "photo": "фото"}
OUTPUT_METHODS = {"text": "текст", "speech": "озвучка", "image": "картинка"}

# ---------- Система 1. Способ ввода ----------
INPUT_SYSTEM_VARS = [
    TIME,
    EXPERIENCE,
    share("share_voice", "Доля голоса"),
    share("share_text", "Доля текста"),
    share("share_photo", "Доля фото"),
    confidence("voice_confidence", "Средняя уверенность распознавания голоса"),
    CrispVariable("last_input", "Последний способ ввода", INPUT_METHODS),
]

# ---------- Система 2. Способ вывода ----------
OUTPUT_SYSTEM_VARS = [
    TIME,
    EXPERIENCE,
    share("share_text", "Доля текста"),
    share("share_speech", "Доля озвучки"),
    share("share_image", "Доля картинки"),
    CrispVariable("input_method", "Способ ввода текущего запроса", INPUT_METHODS),
    confidence("confidence", "Уверенность распознавания запроса"),
    CrispVariable("last_output", "Последний способ вывода", OUTPUT_METHODS),
]

# ---------- Система 3. Вид картинки (блюдо или шаги готовки) ----------
COMPLEXITY = FuzzyVariable(
    "complexity", "Сложность блюда", (0, 10),
    {
        "простое": [(0, 0, 3, 5)],
        "среднее": [(3, 5, 5, 7)],
        "сложное": [(5, 7, 10, 10)],
    },
)

ILLUSTRATION_TYPES = {"dish": "готовое блюдо", "steps": "шаги готовки"}

ILLUSTRATION_SYSTEM_VARS = [
    EXPERIENCE,
    COMPLEXITY,
    share("share_steps", "Доля ответов шагами в истории"),
]
