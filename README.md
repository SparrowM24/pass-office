# Бюро пропусков — заявка на пропуск (вариант 7)

![pipeline](https://github.com/<ВАШ_ЛОГИН>/<РЕПОЗИТОРИЙ>/actions/workflows/pipeline.yml/badge.svg)

FastAPI + SQLAlchemy 2 + PostgreSQL 16. Процесс: посетитель → принимающий сотрудник → бюро пропусков и служба безопасности (параллельная проверка) → выдача пропуска.

Роли (заголовок `X-Role`): `host` (принимающий сотрудник), `pass_office` (бюро пропусков), `security` (служба безопасности), `visitor` (посетитель), `system`. Исполнитель — `X-Actor`.

## Запуск

```bash
export POSTGRES_PASSWORD=change_me
docker compose up -d --build
curl http://localhost:8000/health
```

Документация API: http://localhost:8000/docs

## Пример

```bash
curl -X POST localhost:8000/api/v1/pass-requests \
  -H 'Content-Type: application/json' -H 'X-Role: host' -H 'X-Actor: Иванов' \
  -d '{"visitor_name":"Петров","purpose":"Встреча","visit_date":"2030-01-01","host_name":"Иванов"}'

curl -X POST localhost:8000/api/v1/pass-requests/<id>/actions/submit \
  -H 'Content-Type: application/json' -H 'X-Role: host' -d '{}'
```

## Тесты и линтер (локально)

```bash
pip install -r requirements-dev.txt
# нужен PostgreSQL; пример:
docker run -d --name pg -e POSTGRES_PASSWORD=change_me -e POSTGRES_DB=passes -p 5432:5432 postgres:16-alpine
export POSTGRES_PASSWORD=change_me POSTGRES_HOST=localhost
python -m scripts.create_schema
pytest -q
ruff check .
```

## Секрет в GitHub

Settings → Secrets and variables → Actions → New repository secret: `POSTGRES_PASSWORD`.

## Документация

`docs/` — BPMN, диаграмма состояний, таблица переходов.

