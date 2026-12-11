"""Нечёткий логический вывод (Мамдани) для выбора одного варианта из трёх.

Шаги, которые выполняет infer():
  1. Фаззификация. Каждый вход превращается в степени принадлежности классам.
  2. Импликация. Для каждого правила сила = min(степени условий) * вес.
     Правило, у которого нет какого-то входа, пропускается.
  3. Агрегация. Для каждого варианта выхода берётся максимум сил правил,
     которые за него голосуют. Получается нечёткое множество на выходе,
     например {"text": 0.83, "voice": 0.4, "photo": 0.0}.
  4. Дефаззификация методом максимума. Рекомендуется вариант с наибольшей
     степенью. При ничьей побеждает вариант с большей долей в истории.

Снаружи используются infer_input(), infer_output() и infer_illustration():
на вход словарь чисел, на выход словарь результатов.
"""
from . import rules_answer, rules_image, rules_ui
from .variables import (ILLUSTRATION_SYSTEM_VARS, ILLUSTRATION_TYPES,
                        INPUT_METHODS, INPUT_SYSTEM_VARS, OUTPUT_METHODS,
                        OUTPUT_SYSTEM_VARS)


class FuzzySystem:
    def __init__(self, name, variables, options, rules, tie_break):
        self.name = name
        self.variables = {v.name: v for v in variables}
        self.options = options          # {"voice": "голос", ...}
        self.rules = rules
        self.tie_break = tie_break      # {"voice": "share_voice", ...}

    def fuzzify(self, values):
        """Шаг 1. Отсутствующие входы (None) остаются None."""
        return {
            name: (None if values.get(name) is None else var.fuzzify(values[name]))
            for name, var in self.variables.items()
        }

    def infer(self, values):
        degrees_in = self.fuzzify(values)

        aggregated = {opt: 0.0 for opt in self.options}
        fired, skipped = [], []
        for number, (conds, out, weight, note) in enumerate(self.rules, start=1):
            if any(degrees_in[var] is None for var in conds):
                skipped.append(number)                     # нет входа
                continue
            strength = min(degrees_in[var][term] for var, term in conds.items()) * weight
            if strength > 0:
                fired.append({
                    "number": number,
                    "text": self.rule_text(conds, out),
                    "weight": weight,
                    "strength": round(strength, 3),
                    "note": note,
                })
            aggregated[out] = max(aggregated[out], strength)   # шаг 3

        # шаг 4: метод максимума, при ничьей больше доля в истории
        def sort_key(opt):
            key = self.tie_break.get(opt)
            share = (values.get(key) or 0) if key else 0
            return (round(aggregated[opt], 6), share)

        ranking = sorted(self.options, key=sort_key, reverse=True)
        return {
            "system": self.name,
            "degrees": {k: round(v, 3) for k, v in aggregated.items()},
            "recommended": ranking[0],
            "ranking": ranking,
            "labels": self.options,
            "inputs": values,
            "fuzzified": {k: (None if v is None else {t: round(d, 3) for t, d in v.items()})
                          for k, v in degrees_in.items()},
            "fired": sorted(fired, key=lambda r: -r["strength"]),
            "skipped": skipped,
        }

    def rule_text(self, conds, out):
        parts = []
        for var, term in conds.items():
            v = self.variables[var]
            term_label = v.options[term] if v.kind == "crisp" else term
            parts.append(f"{v.label.lower()} = {term_label}")
        return "если " + " и ".join(parts) + f", то {self.options[out]}"

    def describe(self):
        """Описание переменных для тестовой страницы и графиков."""
        out = []
        for v in self.variables.values():
            item = {"name": v.name, "label": v.label, "kind": v.kind}
            if v.kind == "fuzzy":
                item.update(universe=v.universe, terms=v.terms, unit=v.unit)
            else:
                item.update(options=v.options)
            out.append(item)
        return out


INPUT_SYSTEM = FuzzySystem("input", INPUT_SYSTEM_VARS, INPUT_METHODS,
                           rules_ui.RULES, rules_ui.TIE_BREAK)
OUTPUT_SYSTEM = FuzzySystem("output", OUTPUT_SYSTEM_VARS, OUTPUT_METHODS,
                            rules_answer.RULES, rules_answer.TIE_BREAK)
ILLUSTRATION_SYSTEM = FuzzySystem("illustration", ILLUSTRATION_SYSTEM_VARS, ILLUSTRATION_TYPES,
                                  rules_image.RULES, rules_image.TIE_BREAK)


def infer_input(values: dict) -> dict:
    """Система 1. Рекомендация способа ввода."""
    return INPUT_SYSTEM.infer(values)


def infer_output(values: dict) -> dict:
    """Система 2. Рекомендация способа вывода."""
    return OUTPUT_SYSTEM.infer(values)


def infer_illustration(values: dict) -> dict:
    """Система 3. Что рисовать: готовое блюдо или шаги готовки."""
    return ILLUSTRATION_SYSTEM.infer(values)
