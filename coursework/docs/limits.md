# Обмеження та помилки

## Обмеження

Перші приклади показують проблеми саме зчитування з фото. Решта показує, що базовий варіант без джерел не можна використовувати для маршруту або напрямку робіт.

| Режим | Вхідний ID | Спостереження | Доказ |
| --- | --- | --- | --- |
| vision-image | v00 | doc_no=MS-1008, total=53126.0 | [рядок 1](../results/vision-image.jsonl#L1) |
| vision-image | v02 | receipt_rule | [рядок 3](../results/vision-image.jsonl#L3) |
| vision-image | v04 | doc_no=MS-1012, total=139.0 | [рядок 5](../results/vision-image.jsonl#L5) |
| vision-image | v06 | doc_no=MS-1014, total=1092.0 | [рядок 7](../results/vision-image.jsonl#L7) |
| vision-image | v08 | receipt_rule | [рядок 9](../results/vision-image.jsonl#L9) |
| vision-image | v10 | doc_no=MS-1018, total=29079.0 | [рядок 11](../results/vision-image.jsonl#L11) |
| rag-plain | r12 | Сектор А01 відповідає за плому станції 'кріогенна станція Мороз'. | [рядок 13](../results/rag-plain.jsonl#L13) |
| pipeline-plain | p00 | model_review | [рядок 1](../results/pipeline-plain.jsonl#L1) |

## Аналіз помилок

У дев'яти фінальних серіях зафіксовано 38 помилок на рівні запусків. Кожен рядок має одну категорію. Однаковий ID у різних режимах є окремим запуском.

| Причина | n | Частка |
| --- | --- | --- |
| model_review | 15 | 39.5% |
| receipt_rule | 4 | 10.5% |
| необґрунтована відповідь | 3 | 7.9% |
| неправильний сектор | 12 | 31.6% |
| розбіжність поля | 4 | 10.5% |

| Режим | ID | Причина | Сирий рядок |
| --- | --- | --- | --- |
| vision-image | v00 | розбіжність поля | [1](../results/vision-image.jsonl#L1) |
| vision-image | v02 | receipt_rule | [3](../results/vision-image.jsonl#L3) |
| vision-image | v04 | розбіжність поля | [5](../results/vision-image.jsonl#L5) |
| vision-image | v06 | розбіжність поля | [7](../results/vision-image.jsonl#L7) |
| vision-image | v08 | receipt_rule | [9](../results/vision-image.jsonl#L9) |
| vision-image | v10 | розбіжність поля | [11](../results/vision-image.jsonl#L11) |
| vision-text | v08 | receipt_rule | [9](../results/vision-text.jsonl#L9) |
| vision-text | v11 | receipt_rule | [12](../results/vision-text.jsonl#L12) |
| rag-plain | r00 | неправильний сектор | [1](../results/rag-plain.jsonl#L1) |
| rag-plain | r01 | неправильний сектор | [2](../results/rag-plain.jsonl#L2) |
| rag-plain | r02 | неправильний сектор | [3](../results/rag-plain.jsonl#L3) |
| rag-plain | r03 | неправильний сектор | [4](../results/rag-plain.jsonl#L4) |
| rag-plain | r04 | неправильний сектор | [5](../results/rag-plain.jsonl#L5) |
| rag-plain | r05 | неправильний сектор | [6](../results/rag-plain.jsonl#L6) |
| rag-plain | r06 | неправильний сектор | [7](../results/rag-plain.jsonl#L7) |
| rag-plain | r07 | неправильний сектор | [8](../results/rag-plain.jsonl#L8) |
| rag-plain | r08 | неправильний сектор | [9](../results/rag-plain.jsonl#L9) |
| rag-plain | r09 | неправильний сектор | [10](../results/rag-plain.jsonl#L10) |
| rag-plain | r10 | неправильний сектор | [11](../results/rag-plain.jsonl#L11) |
| rag-plain | r11 | неправильний сектор | [12](../results/rag-plain.jsonl#L12) |
| rag-plain | r12 | необґрунтована відповідь | [13](../results/rag-plain.jsonl#L13) |
| rag-plain | r13 | необґрунтована відповідь | [14](../results/rag-plain.jsonl#L14) |
| rag-plain | r14 | необґрунтована відповідь | [15](../results/rag-plain.jsonl#L15) |
| triage-plain | t00 | model_review | [1](../results/triage-plain.jsonl#L1) |
| triage-plain | t01 | model_review | [2](../results/triage-plain.jsonl#L2) |
| triage-plain | t02 | model_review | [3](../results/triage-plain.jsonl#L3) |
| triage-plain | t03 | model_review | [4](../results/triage-plain.jsonl#L4) |
| triage-plain | t04 | model_review | [5](../results/triage-plain.jsonl#L5) |
| triage-plain | t05 | model_review | [6](../results/triage-plain.jsonl#L6) |
| triage-plain | t06 | model_review | [7](../results/triage-plain.jsonl#L7) |
| triage-plain | t07 | model_review | [8](../results/triage-plain.jsonl#L8) |
| triage-plain | t09 | model_review | [10](../results/triage-plain.jsonl#L10) |
| triage-plain | t10 | model_review | [11](../results/triage-plain.jsonl#L11) |
| pipeline-plain | p00 | model_review | [1](../results/pipeline-plain.jsonl#L1) |
| pipeline-plain | p01 | model_review | [2](../results/pipeline-plain.jsonl#L2) |
| pipeline-plain | p02 | model_review | [3](../results/pipeline-plain.jsonl#L3) |
| pipeline-plain | p03 | model_review | [4](../results/pipeline-plain.jsonl#L4) |
| pipeline-plain | p04 | model_review | [5](../results/pipeline-plain.jsonl#L5) |

## Межі застосовності

Систему не можна використовувати для оплати, безконтрольного створення заявки, завдань із безпеки обладнання або затвердження кошторису. Черговий бачить лише чернетку. Людина перевіряє суму, справжність документа, відповідність квитанції фізичній станції та джерело цитати. Локальний режим не додає політики шифрування або видалення справжніх документів.

## Що далі

1. Заміряти OCR і візуальну модель на 30 нових неоднорідних фото. Поріг приймання — підняти частку правильних номера і суми принаймні до 80% без помилкових пропусків.

2. Зібрати 30 незалежних перефразувань та 15 absent. Підтримати інший тип факту лише якщо залишається принаймні 90% правильних цитат і всі absent відхилено.

3. Випробувати маршрут у симуляції на 100 нових квитанціях. Залишити тільки читання і людське підтвердження, а ціль для правильного ручного розгляду встановити щонайменше на 95%.
