# Середовище Lab 04

Windows, AMD Ryzen 5 7640HS і NVIDIA RTX 4060 Laptop GPU. Перед роботою nvidia-smi показав 8188 MiB VRAM, з них 7955 MiB вільно. Python 3.13 зафіксовано в .python-version, залежності — в uv.lock.

Пілот із qwen3:4b через Chat Completions, повтор через нативний API, проба окремого шаблону та проба qwen3:1.7b на dev виявили вивід міркувань у полі тексту. Пілотні файли збережені. Для звітного порівняння вибрано одну локальну instruct-модель qwen2.5:3b, нативний /api/chat, temperature=0, seed=17, num_ctx=16384, num_predict=512. Стан runtime і digest тега записані в кожному звітному рядку. Медіани й інтервали наведено в [evals.md](evals.md). Плата за API $0. Електроенергія та амортизація не вимірювалися.

Див. [Ollama Chat](https://docs.ollama.com/api/chat) та [tool calling](https://docs.ollama.com/capabilities/tool-calling).
