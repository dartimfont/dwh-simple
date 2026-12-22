`cp .env.example .env`

`docker compose up -d --build `

@'
# Mini-DWH на якорной модели

Мини-хранилище данных с ETL-пайплайном на Airflow 3.x, якорной моделью (Anchor Modeling, 6NF), версионированием атрибутов и валидацией качества данных.

## Архитектура

CSV (data/raw)
   |  extract_load.py
   v
staging.orders_raw / staging.customers_raw      -- сырые данные (всё TEXT)
   |  transform.py: clean_orders / clean_customers (дедупликация, нормализация, отбраковка -> staging.rejected)
   v
dwh.anchor_order / dwh.anchor_customer           -- якоря (только ID + loaded_at)
dwh.knot_status                                  -- узел (справочник статусов)
dwh.attr_order_amount / attr_order_status / attr_customer_city  -- атрибуты с версионированием (valid_from/valid_to)
dwh.tie_order_customer                           -- связь order <-> customer
   |  validate.py
   v
проверки: якоря не пустые, нет инвертированных интервалов, нет дублей открытых версий

Оркестрация: Airflow 3.x (api-server, scheduler, dag-processor), DAG dwh_pipeline:
extract_load -> transform -> validate (ручной запуск, schedule=None).

## Почему якорная модель

- Неразрушающее расширение: новый атрибут — это новая таблица, а не ALTER существующей.
- Версионирование: у атрибутов valid_from/valid_to; значение не перезаписывается — закрывается интервал (UPDATE valid_to = now()), новая версия добавляется через INSERT.
- 6NF: каждая таблица атрибутов хранит один неключевой столбец.
- Идемпотентность: IS DISTINCT FROM + уникальные частичные индексы WHERE valid_to IS NULL не дают плодить версии при повторных запусках.

## Модель данных

Таблица | Роль | Ключ
dwh.anchor_order | якорь заказа | order_id
dwh.anchor_customer | якорь клиента | customer_id
dwh.knot_status | узел (справочник статусов) | status_id / status_name UNIQUE
dwh.attr_order_amount | атрибут суммы | (order_id, valid_from)
dwh.attr_order_status | атрибут статуса | (order_id, valid_from)
dwh.attr_customer_city | атрибут города | (customer_id, valid_from)
dwh.tie_order_customer | связь order -> customer (1:N) | (order_id, customer_id, valid_from)

Уникальные частичные индексы WHERE valid_to IS NULL гарантируют «не более одной открытой версии на сущность».

## Запуск

cp .env.example .env
docker compose up -d --build

- UI Airflow: http://localhost:8080 (логин admin / admin — создаётся в airflow-init).
- DAG dwh_pipeline -> Trigger DAG (ручной запуск).

### Только ETL (без Airflow)

docker compose --profile etl run --rm etl

### Генерация тестовых данных

python scripts/generate_data.py   # 50 порций x 15k = ~780k строк, с «грязью»

## Версионирование: пример

Изменить amount у заказа в staging.orders_raw, запустить transform, затем:

SELECT order_id, amount, valid_from, valid_to
FROM dwh.attr_order_amount
WHERE order_id = 1
ORDER BY valid_from;

Будет 2 строки: старая (valid_to IS NOT NULL) и новая (valid_to IS NULL).

## Аналитические запросы (sql/analytics/)

- running_total.sql — накопительная сумма по клиенту (оконная функция, ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW).
- top_status.sql — распределение статусов (JOIN якоря + атрибута + узла, RANK()).
- customers_without_orders.sql — клиенты без заказов (LEFT JOIN ... WHERE ... IS NULL).

## Производительность (батчи в transform)

- upsert_anchors, build_ties — executemany (список словарей в conn.execute).
- build_attributes_*, build_customer_city — временные таблицы (TEMP ... ON COMMIT DROP) + UPDATE ... FROM + INSERT ... SELECT с IS DISTINCT FROM.
- Результат на ~1 млн строк: ~8 минут (было ~25 минут при построчном цикле).

## Особенности Airflow 3.x (что настроено)

- AIRFLOW__API_AUTH__JWT_SECRET — общий секрет для scheduler/api-server (иначе Invalid auth token).
- AIRFLOW__CORE__EXECUTION_API_SERVER_URL=http://airflow-api-server:8080/execution/.
- airflow-dag-processor — отдельный сервис (в Airflow 3.x парсинг DAG вынесен из scheduler).
- AIRFLOW__CORE__AUTH_MANAGER=...FabAuthManager + apache-airflow-providers-fab — чтобы работал airflow users create.
- pandas/SQLAlchemy совместимы с to_sql(..., engine) (без Connection.cursor).

## Ограничения пет-проекта

- Metadata Airflow хранится в схеме public той же БД (postgres_db), что и DWH (staging/dwh). В проде — отдельная БД.
- 1 млн строк — тестовый объём; в проде нужны партиционирование, инкрементальная загрузка, Spark/Trino.
- Параллелизм задач DAG не используется (последовательный transform.main()), чтобы не гонять 1 млн строк через XCom.
'@ | Set-Content -Encoding UTF8 README.md