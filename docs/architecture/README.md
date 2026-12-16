# Лабораторная 2. Список клиентских правок

context.puml показывает участников, containers.puml — проектируемые зависимости. В прототипе UI импортирует текст локально. Пример истории открывается отдельной ссылкой. Сервис AI отдаёт только /health. Целевой обмен описан в [OpenAPI](../../api/openapi.yaml) и [схеме анализа](../ai-pipeline.md). Внешний провайдер показан для целевой версии.

Из корня репозитория:

    npx aact@beta check
    docker compose -f compose.dev.yml up -d --build --wait
    docker compose -f compose.dev.yml ps

Интерфейс доступен на http://localhost:8080, API — на http://localhost:8000/docs. Файл базы сохраняется в томе project-data. Остановить стенд можно командой docker compose -f compose.dev.yml down.

Ревью с Product охватывает участников, границу системы и цену решения в ADR-001. Контракт обработчика согласуется с AI Engineer отдельно.
