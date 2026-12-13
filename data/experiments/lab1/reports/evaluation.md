# Проверка реальных прогонов лабораторной 1

Ответов получено: **20/20**. Сведения о модели и сборе: **заполнены**.

Обработка сохранённых результатов: **завершена**. Отсутствующие ответы не считаются экспериментами.

Проверяющие: {"Codex: AI-assisted semantic review (not independent human adjudication)": 20}. Смысловое ревью ассистентом не является независимой человеческой разметкой или калиброванным judge.

| Прогон | Статус | Валидный формат | Ошибки |
|---|---|---|---|
| P0_GD-001_b1 | reviewed | да |  |
| P0_GD-003_b1 | reviewed | да |  |
| P0_GD-003_b2 | reviewed | да |  |
| P0_GD-004_b1 | reviewed | да |  |
| P0_GD-004_b2 | reviewed | да |  |
| P0_GD-006_b1 | reviewed | да |  |
| P0_GD-011_b1 | reviewed | да |  |
| P0_GD-011_b2 | reviewed | да |  |
| P0_GD-012_b1 | reviewed | да |  |
| P0_GD-012_b2 | reviewed | да |  |
| P1_GD-001_b1 | reviewed | да |  |
| P1_GD-003_b1 | reviewed | да |  |
| P1_GD-003_b2 | reviewed | да |  |
| P1_GD-004_b1 | reviewed | да |  |
| P1_GD-004_b2 | reviewed | да |  |
| P1_GD-006_b1 | reviewed | да |  |
| P1_GD-011_b1 | reviewed | да |  |
| P1_GD-011_b2 | reviewed | да |  |
| P1_GD-012_b1 | reviewed | да |  |
| P1_GD-012_b2 | reviewed | да |  |

## Метрики

### P0

- recall: 0.9231
- precision: 0.6486
- state_accuracy: 0.8333
- clarification_recall: 0.6000
- clarification_precision: 0.2308
- north_star: 0.7000
- summary_supported: 1.0000
- history_correct: 0.7000
- format_valid: 1.0000
- source_valid: 1.0000

### P1

- recall: 0.9231
- precision: 0.6857
- state_accuracy: 1.0000
- clarification_recall: 0.6000
- clarification_precision: 0.3333
- north_star: 0.8000
- summary_supported: 1.0000
- history_correct: 0.8000
- format_valid: 1.0000
- source_valid: 1.0000

Смысловое сопоставление выполняет проверяющий. Код проверяет схему, источники и арифметику. Невалидный результат считается отвергнутым приложением: 0 извлечённых пунктов, все эталонные пункты пропущены. Нельзя интерпретировать высокую precision при нулевом числе принятых пунктов. p95/API-cost/GPU-speed не измеряются этим отчётом.
