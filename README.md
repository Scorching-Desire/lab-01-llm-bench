# lab-01-llm-bench

Lab 01: відтворюваний LLM bench для маршрутизації звернень навчального makerspace.
[Офіційне завдання](https://koldovsky.github.io/2026-2027-practical-genai-agentic-course/labs/01-llm-bench).
Звіт і чесний статус кожної вимоги: [docs/lab1/README.md](docs/lab1/README.md).

## Lab 04 · Агент звірки квитанцій

[Звіт Lab 04](docs/lab4/README.md) та [офіційне завдання](https://koldovsky.github.io/2026-2027-practical-genai-agentic-course/labs/04-agentic-systems/). Відтворіть таблиці з вимірювань у чистому клоні двома командами:

```powershell
python -m uv sync --locked --python 3.13
python -m uv run python scripts/report.py agent agent_flips agent_fails safety
```

Для живого повтору встановіть `ollama pull qwen2.5:3b`, запустіть Ollama на 127.0.0.1:11434 і виконайте:

```powershell
python -m uv run python -m bench.agent --split test --only t010,t012 --seed 17 --out results/lab4/defense.jsonl
python -m uv run python scripts/replay.py --summary results/lab4/02-loop-final-a.jsonl
```

Повтор із моделлю дописує виміри. Другу команду можна виконати офлайн.

## Lab 03 · RAG та адаптація

[Звіт Lab 03](docs/lab3/README.md) і [офіційне завдання](https://koldovsky.github.io/2026-2027-practical-genai-agentic-course/labs/03-rag-adaptation/).
Потрібні Python 3.13, установлений uv і запущений Ollama з локальним `bge-m3:latest`. У свіжому клоні перша команда синхронізує locked-залежності та будує індекс, друга відтворює таблицю з опублікованих JSONL.

```powershell
python -m uv run --locked --python 3.13 python -m bench.index --backend both --rebuild
python -m uv run --locked python scripts/report.py lines lines_flips
```

Живий повтор на цій машині використовує імпортовану базову Q8-модель і той самий індекс.

```powershell
python -m uv run python -m bench.answer --line rag --model lab3-base --qid q00,q05,multi0 --out results/lab3/06-replay.jsonl
```

Побудову власної Q8-бази й адаптера описано в [adapt.md](docs/lab3/adapt.md). Ваги лежать локально в ігнорованій `models/lab3/`. Перевірки без моделей — `python -m uv run pytest`, `python -m uv run python scripts/validate_corpus.py --attacks data/lab3/attacks.jsonl`, `python -m uv run python scripts/check_leak.py` та `python -m uv run python scripts/audit_lab3.py`.

## Lab 02 · Витяг полів із квитанцій makerspace

[Звіт Lab 02](docs/lab2/README.md) і [офіційне завдання](https://koldovsky.github.io/2026-2027-practical-genai-agentic-course/labs/02-genai-service/).
Дві команди відтворюють головну таблицю із сирих вимірів. API-ключ для звіту не потрібен.

```powershell
python -m uv sync --locked
python -m uv run python scripts/report.py modality mod_flips fields gen verify
```

Живий запуск рекомендованої конфігурації потребує локально налаштованого `GEMINI_API_KEY`.

```powershell
python -m uv run python -m bench.service --in data/lab2/media/s008.clean.png --model gemini-lite-native --mode B --no-repair
```

Для автономного запуску встановіть `bonsai-2:2b` в Ollama та задайте `--model local-vision-extract --prompt prompts/lab2-fields-v2.md`. Виміряна точність цієї конфігурації наведена у [звіті за полями](docs/lab2/fields.md).

## Відтворення головної таблиці з новими викликами — 3 команди

Передумови: Python 3.13 через uv, запущений Ollama з qwen3:1.7b і контекстом 16384. `LOCAL_MODEL` у локальному .env має відповідати картці. Ключ хмарної моделі для цих команд не потрібен. `python -m uv` використано, щоб команди працювали й без uv.exe у PATH; потрібен установленний пакет uv (`python -m pip install --user uv`).

```powershell
python -m uv sync --locked
python -m uv run python -m bench.run --prompt prompts/v4.md --model local --split test --mode B
python -m uv run python scripts/report.py structured
```

Runner дописує наступні attempt; report бере останню успішну відповідь/id. Для продовження перерваного виміру додайте `--resume` до другої команди. Повторний прогін може змінити числа; хеші й параметри дозволяють пояснити розбіжність.

## Перегенерація закомічених таблиць без моделей

```powershell
python -m uv sync --locked
python -m uv run python scripts/report.py
```

## Перевірки

```powershell
python -m uv run pytest
python -m uv run ruff check .
python -m uv run python scripts/validate_golden.py --tools data/tool_cases.jsonl
python -m uv run python scripts/audit.py
```

`audit.py` повертає ненульовий код за пропущених обов’язкових доказів; це не замінюється зеленими unit tests.
Повна локальна матриця: `python -m uv run python scripts/benchmark.py --stage all`. Крок 02 повторно запускайте окремими скриптами в нові --out; кроки 03–05 підтримують resume.

## Локальний сервер

```powershell
$env:OLLAMA_CONTEXT_LENGTH = '16384'
$env:OLLAMA_NUM_PARALLEL = '1'
ollama serve
```

Тримайте сервер запущеним; змінні повинні бути в середовищі процесу сервера. `python -m uv run python scripts/local_probe.py` перевіряє канарку без хмарних викликів. `check_env.py --live` викликає також хмару й витрачає квоту; для відновлення вимірів використовуйте вибраний alias у cloud_benchmark.py.
На машині виконання портативний Ollama встановлено в `%LOCALAPPDATA%/Lab01-Ollama`; бінарні файли й моделі не входять у git.

## Хмара й секрети

Скопіюйте .env.example у .env лише якщо .env ще не існує. Впишіть ключ локально; .env не комітиться. Реальні Gemini-прогони та обмеження пілота 3.8 описані у [gemini.md](docs/lab1/gemini.md). Основний хмарний кандидат — окремо зафіксований gemini-3.1-flash-lite. Повноту доказів перевіряє [audit.md](docs/lab1/audit.md).

Для відновлення вибраної хмарної матриці з уже отриманих відповідей:
```powershell
python -m uv run python scripts/cloud_benchmark.py --family lite --workers 1 --max-rpm 8
python -m uv run python scripts/report.py
```
Диспетчер пропускає успішні id. Для нового незалежного вимірювання потрібні окремі вихідні файли; не видаляйте старі результати.

Студентське чат-порівняння завершено: [аналіз, 20 відповідей і скриншотів](docs/lab1/chat-comparison.md). Для повторення: [покрокова інструкція](docs/lab1/chat-guide.md), [5 готових промптів](docs/lab1/chat/prompts/).
