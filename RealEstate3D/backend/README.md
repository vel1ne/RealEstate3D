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

## Импорт объявлений об аренде

После заполнения справочников выполните импорт 43 объявлений из файла `app/db/data/commercial_rent_batch.json`.

```powershell
docker compose exec api python -m app.db.commercial_rent
```

При локальном запуске без контейнера используйте `python -m app.db.commercial_rent` из папки `backend` с активным виртуальным окружением. Команда также принимает путь к другому JSON той же структуры. Повторный импорт пропускает уже добавленные пары площадки и идентификатора объявления, сохраняя правки каталога. В выгрузке есть ссылка на объявление и идентификатор здания OSM. Доступность в источнике неизвестна, поэтому при соблюдении остальных условий объявления появятся в группе «Требуют уточнения».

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

## Контракт формы LocaBiz

`POST /api/v1/locabiz/search` принимает объект, который формирует `currentQuery()` в [прототипе LocaBiz](../frontend/locabiz/README.md). Категории `0`, `1`, `2` и `3` соответствуют стрит-ритейлу и общепиту, офисам, складам и производству. `min` и `max` задают включительный диапазон площади в м². `budget` — максимальная полная ставка аренды в ₽ за месяц. `area` — название района или `Любой`. Элементы `profile` передаются в порядке полей второго шага формы.

```json
{
  "category": 2,
  "min": 400,
  "max": 650,
  "budget": 350000,
  "area": "Заводской",
  "profile": ["от 2", "от 6 м", "Обязательно", "Любой"]
}
```

Ответ использует `matches`, `needs_verification` и `criteria` из API подбора и возвращает до 20 объектов в каждой группе. У площади в `criteria` есть отдельные проверки `gte` и `lte`. Варианты «Любой», «Любая» и «Любые» пропускают соответствующую проверку. Для витрин «Желательно» добавляет предпочтение. Средний трафик означает «средний или выше».

На существующей базе повторно выполните `python -m app.db.seed`, чтобы создать определения полей LocaBiz. При конфликте имени или типа seed выводит предупреждение и сохраняет существующее определение. Для заполнения карточек используйте `district` и профильные `filter_values`. Типы полей доступны через `GET /api/v1/property-types/{slug}/filters`.

| Ниша | Профильные поля каталога |
| --- | --- |
| Стрит-ритейл и общепит | `pedestrian_traffic_level` (0 — низкий, 1 — средний, 2 — высокий), `power_kw`, `display_windows`, `first_line_entrance`, `kitchen_exhaust` (`separate`) |
| Офисы и коворкинги | `office_class` (`A`, `B`), `office_layout` (`open`, `cabinet`), `minutes_to_stop`, `on_site_parking` |
| Склады и логистика | `truck_access_count` (количество въездов), `ceiling_height_m`, `loading_ramp`, `temperature_mode` (`heated`, `refrigerated`) |
| Производство и цеха | `power_kw`, `ventilation` (`supply_exhaust`), `ceiling_height_m`, `truck_access` |

Если в старой карточке склада указано `truck_access: false` и количество въездов отсутствует, при подборе количество считается равным нулю. При `truck_access: true` количество без отдельного значения требует уточнения.

Прототип из GitHub выполняет поиск по встроенному демокаталогу. Для серверного подбора клиенту нужно отправить результат `currentQuery()` на этот маршрут и отобразить обе группы ответа. При одновременном локальном запуске используйте API на порту `8000`, а прототип на `8001` (`python -m http.server 8001` из `frontend/locabiz`). Этот адрес включён в стандартные настройки CORS.

Для LocaBiz поле `score` возвращает рейтинг по выбранным фильтрам. Поле `rating` содержит покрытие и начисления по критериям. [Контракт рейтинга и ТЗ для фронтенда](../ml/docs/locabiz_rating_integration.md).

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
