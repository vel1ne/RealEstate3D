# Backend RealEstate3D

FastAPI, PostgreSQL и Alembic для каталога коммерческой недвижимости Саратова, персонального подбора и складской карты. OpenAPI доступен по адресу <http://localhost:8000/docs>.

## Запуск

Команды выполняются из `RealEstate3D/backend`. Compose поднимает PostgreSQL на `127.0.0.1:5433`, применяет миграции и запускает API на `127.0.0.1:8000`.

```powershell
docker compose up --build -d
docker compose exec api python -m app.db.seed
Invoke-RestMethod http://localhost:8000/health/db
```

Для локальной разработки с Python 3.12 достаточно запустить только контейнер `db`. При использовании собственного PostgreSQL укажите его адрес в `.env`. Если файл уже существует, сохраните его и проверьте `DATABASE_URL`.

```powershell
docker compose up -d db
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

`app.db.seed` заполняет справочники типов помещений и их характеристик. Его можно запускать повторно. Чтобы использовать `POST`, `PATCH` и `DELETE` для каталога и справочников, задайте `ADMIN_TOKEN` в `.env` и передавайте заголовок `Authorization: Bearer <token>`. Для другого адреса фронтенда измените `CORS_ORIGINS` в `.env` на JSON-массив разрешённых источников.

## Каталог и персональный подбор

Получите UUID нужного типа из `GET /api/v1/property-types/` и список характеристик из `GET /api/v1/property-types/{slug}/filters`. В каталоге (`/api/v1/properties/`) характеристики передаются в `filter_values` по их `slug`. Для объекта также можно указать `availability` (`available`, `unavailable` или `unknown`), `source_url` и `availability_checked_at` с часовым поясом. Источник указывается для карточки целиком, дата относится к проверке доступности.

Пример тела `POST /api/v1/recommendations` для подбора склада:

```json
{
  "property_type_id": "<UUID типа warehouse>",
  "requirements": {
    "area_m2": {"operator": "gte", "value": 400},
    "power_kw": {"operator": "gte", "value": 150},
    "truck_access": {"operator": "eq", "value": true},
    "rent_month_rub": {"operator": "lte", "value": 350000}
  },
  "preferences": {
    "rent_month_rub": {"operator": "lte", "value": 280000, "weight": 3}
  },
  "limit": 20
}
```

В `matches` возвращаются доступные помещения, которые удовлетворяют обязательным условиям. В `needs_verification` попадают варианты без подтверждения доступности или с неизвестной обязательной характеристикой. Известное нарушение обязательного условия или статус `unavailable` исключают объект. `limit` применяется к каждому списку.

`criteria` показывает фактическое и целевое значения каждого условия и результат сравнения. Итоговый балл от 0 до 100 — взвешенное среднее по предпочтениям. Выполненное предпочтение получает 100 баллов. При числовом отклонении от минимума или максимума балл уменьшается пропорционально отклонению от цели до 0. Несовпадение при `eq` и отсутствие значения дают 0 для этого предпочтения, при этом `criteria.status` указывает причину. Для объектов на уточнении и запросов без предпочтений итоговый `score` равен `null`.

## Карта и данные команды

| Запрос | Данные |
| --- | --- |
| `GET /recommendations` | GeoJSON `FeatureCollection` с `properties.score`. Параметры `profile` (`universal`, `transit`, `city`), `min_score` и `limit`. |
| `GET /api/v1/buildings/{osm_id}` | Карточка `{building, offers}` со снимками предложений. Идентификатор OSM знаковый. Предложения помечены `historical`. |

Карта читает `../ml/out/warehouse_results.sqlite`, который описан в [документации ML](../ml/README.md). Путь можно переопределить через `WAREHOUSE_RESULTS_PATH`. Если файла ещё нет, карта получает пустой GeoJSON с `data_status: "not_loaded"`. Балл на карте оценивает расположение для складского сценария. Тип объекта берётся из данных модели, а наличие доступных помещений проверяется в каталоге.

Для исторических карточек возьмите `saratov_site_handoff.zip` или `frontend/building_cards.json` из пакета, собранного по [инструкции передачи данных](../data_engineering/docs/09_site_handoff.md). Импорт проверяет ключи, дубли офферов и оценки. При успешном импорте весь снимок карточек заменяется одной транзакцией. Эти карточки хранятся отдельно от каталога текущих помещений.

```powershell
.\.venv\Scripts\python.exe -m app.db.site_data C:\data\saratov_site_handoff.zip
```

Загрузка файлов в контейнер из заранее подготовленных выгрузок:

```powershell
docker compose cp ../ml/out/warehouse_results.sqlite api:/data/warehouse_results.sqlite
docker compose cp C:\data\saratov_site_handoff.zip api:/data/saratov_site_handoff.zip
docker compose exec api python -m app.db.site_data /data/saratov_site_handoff.zip
```

Для данных карты сохраняйте атрибуцию © OpenStreetMap contributors, ODbL 1.0.

## Проверки

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
```

Чтобы включить тесты с реальным PostgreSQL, задайте `TEST_DATABASE_URL` для тестовой БД. Тесты поднимают и удаляют собственные временные схемы. Миграции в тестовой БД можно проверить командой `python -m alembic upgrade head`, указав её в `DATABASE_URL`.
