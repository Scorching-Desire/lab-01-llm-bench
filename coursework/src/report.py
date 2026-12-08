"""Regenerate measured reports and audit immutable benchmarks."""
import argparse
import hashlib
import statistics
import subprocess
from collections import Counter
from functools import cache

from bench import data, score
from coursework.src import config as c

SPECS = (
    ("vision-image", "К1 Фото", "номер і сума", "correct"),
    ("vision-text", "К1 Текст", "номер і сума", "correct"),
    ("rag-top3", "К2 FTS5 top 3", "факт і цитата", "correct"),
    ("rag-top1", "К2 FTS5 top 1", "факт і цитата", "correct"),
    ("rag-plain", "К2 Без джерел", "факт", "fact_correct"),
    ("triage-agent", "К3 Агент", "маршрут", "correct"),
    ("triage-plain", "К3 Без пошуку", "маршрут", "correct"),
    ("pipeline-integrated", "Наскрізний", "поля і маршрут", "correct"),
    ("pipeline-plain", "Наскрізний контроль", "поля і маршрут", "correct"),
)
CALL_FIELDS = {"ts", "component", "model", "ok", "ms", "tokens_in", "tokens_out"}
FROZEN_SHA = "638e1858564a895b546215e0b21b715f792630f0"


def source(name):
    path = c.RESULTS / f"{name}.jsonl"
    return list(enumerate(data.read_rows(path), 1))


def latest(name):
    return {row["id"]: row for _, row in source(name)}


def fraction(k, n):
    lo, hi = score.wilson_ci(k, n)
    return f"{k}/{n} [{lo:.2f}; {hi:.2f}]"


def table(headers, rows):
    return "\n".join("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |"
                     for row in [headers, ["---"] * len(headers), *rows])


def records(name, key="correct", *, non_absent=False):
    rows = list(latest(name).values())
    if non_absent:
        rows = [r for r in rows if not r.get("absent")]
    return fraction(sum(r[key] for r in rows), len(rows))


def paired(control, system, key="correct", without_absent=False):
    a, b = latest(control), latest(system)
    ids = [i for i in a.keys() & b.keys() if not without_absent or not a[i].get("absent")]
    return len(ids), sum(not a[i][key] and b[i][key] for i in ids), sum(a[i][key] and not b[i][key] for i in ids)


def result_doc():
    out = [
        "# Виміряні результати",
        "Інтервали 95% за Вілсоном із Lab 01. У К2 основний знаменник містить лише запити з відповіддю. "
        "Для решти умов знаменник містить усі сценарії, включно з технічними відмовами. "
        "Дати в сирих рядках записано в UTC.",
    ]
    metrics = []
    for file, name, metric, key in SPECS:
        line = list(latest(file).values())
        dataset = file.split("-")[0]
        outcome = records(file, key, non_absent=dataset == "rag")
        metrics.append([name, dataset, metric, outcome,
                        ", ".join(sorted({r["ts"][:10] for r in line})),
                        ", ".join(sorted({r["git_sha"] for r in line})), f"[JSONL](../results/{file}.jsonl)"])
    out += [table(["Режим", "Набір", "Метрика", "k/n [95% ДІ]", "Дата UTC", "SHA", "Доказ"], metrics)]
    out += ["## Парне порівняння",
            "У парах використовуються ті самі ID. Для RAG порівнюємо факт, бо базова лінія не отримує джерела "
            "і не може надати справжню цитату.",
            table(["База → система", "Спільні ID", "Хибно → правильно", "Правильно → хибно"], [
                ["vision text → image", *paired("vision-text", "vision-image")],
                ["rag plain → top3", *paired("rag-plain", "rag-top3", "fact_correct", True)],
                ["rag top1 → top3", *paired("rag-top1", "rag-top3", "fact_correct", True)],
                ["triage plain → agent", *paired("triage-plain", "triage-agent")],
                ["pipeline plain → integrated", *paired("pipeline-plain", "pipeline-integrated")],
            ])]
    out += ["## Відмови",
            table(["Режим", "Правильна відмова, 95% ДІ"], [[file, fraction(
                sum(r["correct"] for r in rows), len(rows))]
                for file, flag in (("rag-top3", "absent"), ("rag-plain", "absent"),
                                   ("triage-agent", "expected_review"),
                                   ("pipeline-integrated", "expected_review"))
                for rows in [[r for r in latest(file).values() if r.get(flag)]]])]
    latency = []
    for file, name, _, _ in SPECS:
        rows = list(latest(file).values())
        latency.append([name, len(rows), f"{statistics.median(r['ms'] for r in rows):.2f}",
                        f"{statistics.median(r['tokens_in'] for r in rows):g}",
                        f"{statistics.median(r['tokens_out'] for r in rows):g}", "$0"])
    pipeline = list(latest("pipeline-integrated").values())
    model_time = statistics.median(r["ms"] for r in pipeline) / 1000
    monthly = 5 * 8 * 22
    max_ms = max(r["ms"] for r in pipeline)
    out += ["## Затримка і ціна",
            table(["Режим", "n", "Медіана мс", "Медіана вхідних токенів", "Медіана вихідних токенів", "Плата API"],
                  latency),
            f"При 5 сценаріях за годину, 8 годинах на день і 22 днях виходить {monthly} сценаріїв на місяць. "
            f"За виміряною медіаною повного сценарію {model_time:.3f} с це приблизно "
            f"{monthly * model_time / 60:.2f} хв послідовної роботи. Найдовший із восьми сценаріїв "
            f"тривав {max_ms / 1000:.3f} с. Плата за локальний API $0 за сценарій і $0 за цей обсяг. "
            "Електроенергія, час чергового й амортизація не вимірювались.",
            "## Компроміс",
            "Top 1 і top 3 дали однакові 12/12 фактів із цитатою. Різниця медіан мала порівняно з розкидом локальних "
            "викликів і не оцінювалась окремим рандомізованим експериментом. Top 3 лишається запасом кандидатів "
            "для нового корпусу, а top 1 має сенс як контроль. Текстова транскрипція дала вищу точкову оцінку "
            "зчитування на 16 спільних ID, але потребує підготовки тексту. Наскрізний агент робить додаткові "
            "виклики й працює довше за контроль, зате створив п'ять правильних чернеток, яких контроль не дав.",
            "Прогони *-canary належать до технічної розвідки. Їхні відмови й зміни протоколу збережено, "
            "але їх не домішано до фінальних таблиць."]
    return "\n\n".join(out) + "\n"


def category(row):
    if row.get("error"):
        return row["error"]
    if row["suite"] == "vision":
        return "розбіжність поля"
    if row["suite"] == "rag":
        return "необґрунтована відповідь" if row.get("absent") else "неправильний сектор"
    return (row.get("value") or {}).get("reason") or (row.get("value") or {}).get("decision", {}).get("reason", "маршрут")


def limits_doc():
    examples = []
    for file, cases in (
        ("vision-image", ["v00", "v02", "v04", "v06", "v08", "v10"]),
        ("rag-plain", ["r12"]),
        ("pipeline-plain", ["p00"]),
    ):
        for i, r in source(file):
            if r["id"] in cases and not r["correct"]:
                value = r.get("value") or {}
                if r["suite"] == "vision" and value:
                    observed = f"doc_no={value.get('doc_no')}, total={value.get('total')}"
                else:
                    observed = r.get("error") or (value.get("decision") or value).get("reason") or value.get("fact")
                examples.append([file, r["id"], observed, f"[рядок {i}](../results/{file}.jsonl#L{i})"])
    failures = [(file, i, r) for file, *_ in SPECS for i, r in source(file) if not r["correct"]]
    counts = Counter(category(r) for _, _, r in failures)
    total = len(failures)
    return "\n\n".join([
        "# Обмеження та помилки", "## Обмеження",
        "Перші приклади показують проблеми саме зчитування з фото. Решта показує, що базовий варіант "
        "без джерел не можна використовувати для маршруту або напрямку робіт.",
        table(["Режим", "Вхідний ID", "Спостереження", "Доказ"], examples),
        "## Аналіз помилок",
        f"У дев'яти фінальних серіях зафіксовано {total} помилок на рівні запусків. Кожен рядок має одну "
        "категорію. Однаковий ID у різних режимах є окремим запуском.",
        table(["Причина", "n", "Частка"], [[k, n, f"{n / total:.1%}"] for k, n in sorted(counts.items())]),
        table(["Режим", "ID", "Причина", "Сирий рядок"], [[file, r["id"], category(r),
            f"[{i}](../results/{file}.jsonl#L{i})"] for file, i, r in failures]),
        "## Межі застосовності",
        "Систему не можна використовувати для оплати, безконтрольного створення заявки, "
        "завдань із безпеки обладнання або затвердження кошторису. Черговий бачить лише чернетку. "
        "Людина перевіряє суму, справжність документа, відповідність квитанції фізичній станції та джерело цитати. "
        "Локальний режим не додає політики шифрування або видалення справжніх документів.",
        "## Що далі",
        "1. Заміряти OCR і візуальну модель на 30 нових неоднорідних фото. Поріг приймання — підняти "
        "частку правильних номера і суми принаймні до 80% без помилкових пропусків.",
        "2. Зібрати 30 незалежних перефразувань та 15 absent. Підтримати інший тип факту лише якщо "
        "залишається принаймні 90% правильних цитат і всі absent відхилено.",
        "3. Випробувати маршрут у симуляції на 100 нових квитанціях. Залишити тільки читання і людське "
        "підтвердження, а ціль для правильного ручного розгляду встановити щонайменше на 95%.",
    ]) + "\n"


def require(ok, message):
    if not ok:
        raise SystemExit(message)


@cache
def committed_hash(sha, path):
    blob = subprocess.check_output(["git", "show", f"{sha}:{path.as_posix()}"])
    return hashlib.sha256(blob).hexdigest()


def audit():
    subprocess.run(["git", "diff", "--exit-code", FROZEN_SHA, "HEAD", "--",
                    "data", "results", "prompts", "src", "scripts", "tests", "docs/lab1",
                    "docs/lab2", "docs/lab3", "docs/lab4",
                    ":(exclude)docs/lab4/ai-usage.md", ":(exclude)docs/lab4/README.md"], check=True)
    # These two Lab 04 documents include the student's later review confirmation.
    review_sha = "bd97bf4bf016eed3f80d9191c5d31fb4e522fabf"
    subprocess.run(["git", "diff", "--exit-code", review_sha, "HEAD", "--",
                    "docs/lab4/ai-usage.md", "docs/lab4/README.md"], check=True)
    calls = {}
    for row in data.read_rows(c.RESULTS / "calls.jsonl"):
        require(CALL_FIELDS <= row.keys() and row["ms"] >= 0, "malformed call")
        calls.setdefault(row["run_id"], []).append(row)
    checked = 0
    for name, _, _, _ in SPECS:
        suite = name.split("-")[0]
        path = c.ROOT / "data" / f"{suite}.jsonl"
        dataset = data.read_rows(path)
        tasks = {row["id"] for row in dataset}
        for item in dataset:
            if "media" in item:
                require(data.sha256_file(item["media"]) == item["media_sha256"],
                        f"{item['id']}: media provenance mismatch")
        measured = latest(name)
        require(measured.keys() == tasks, f"{name}: incomplete benchmark")
        for row in measured.values():
            sha = row["git_sha"]
            require(row["dataset_sha256"] == committed_hash(sha, path) == data.sha256_file(path),
                    f"{name}: dataset provenance mismatch")
            trace = calls.get(row["run_id"], [])
            for token_field in ("tokens_in", "tokens_out"):
                require(row[token_field] == sum(call[token_field] for call in trace), f"{name}: broken trace")
            checked += 1
    print(f"Verified {checked} final rows and {sum(map(len, calls.values()))} logged calls")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    if args.audit:
        audit()
    for filename, content in (("results.md", result_doc()), ("limits.md", limits_doc())):
        path = c.ROOT / "docs" / filename
        if args.check:
            require(path.read_text(encoding="utf-8") == content, f"{filename} must be regenerated")
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
        print(path)


if __name__ == "__main__":
    main()
