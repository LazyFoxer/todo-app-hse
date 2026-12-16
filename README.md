# Приложение для управления задачами (To-Do App)

Учебный Backend на FastAPI. Пользователи ведут собственные задачи и категории, отмечают выполнение, указывают фактическую длительность и получают прогноз. Приоритет 1 - низкий, 2 - средний, 3 - высокий. Сроки передаются в ISO 8601 с часовым поясом. При удалении категории задачи сохраняются без категории.

## Запуск на Windows (PowerShell)

Установите Python 3.12, Git и Docker Desktop. Запустите Docker Desktop. Распакуйте ZIP. Откройте папку с compose.yaml в VS Code, затем терминал PowerShell.

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
Замените значение JWT_SECRET_KEY в `.env` на выведенную строку. Не публикуйте `.env`.

```powershell
docker compose up --build -d
docker compose logs app
```
Откройте http://localhost:8000/docs. Миграции Alembic автоматически создают SQLite при запуске. Docker volume сохраняет данные. Redis получает события изменения статуса и хранит последнее событие 60 секунд. Pub/Sub не является гарантированной доставкой. Остановка: `docker compose down` (без `-v`, чтобы сохранить данные).

## Проверка в Swagger

1. POST `/api/v1/auth/register`: `{"username":"student","password":"example12345","first_name":"Олег","last_name":"Сорокин"}`.
2. POST `/api/v1/auth/login`: `{"username":"student","password":"example12345"}`. Скопируйте access_token, нажмите Authorize и вставьте сам токен без префикса Bearer.
3. POST `/api/v1/categories`: `{"name":"Учёба"}`. Запомните id категории.
4. POST `/api/v1/tasks`: `{"title":"Изучить FastAPI","category_id":1,"priority":3,"due_at":"2027-01-15T18:00:00+03:00"}`. Подставьте реальный id категории.
5. GET `/api/v1/tasks` с фильтрами completed, category_id, page, page_size, sort, direction. Для высоких приоритетов сначала: sort=priority, direction=desc.
6. PATCH `/api/v1/tasks/{item_id}/status`: `{"completed":true,"duration_minutes":45}`. Для возврата в невыполненные: `{"completed":false}`.
7. GET `/api/v1/tasks/prediction` с category_id или без него. Прогноз - среднее фактическое время завершённых задач выбранной категории, при отсутствии данных - среднее по пользователю; без истории возвращается null. Это статистическая базовая модель, не нейросеть. Фактическое время вводится пользователем, не измеряется автоматически.
8. POST `/api/v1/auth/refresh` с refresh_token из ответа входа. Токен одноразовый. POST `/api/v1/auth/change-password` с old_password и new_password отзывает прежние сессии.

## Тесты

```powershell
docker compose exec -e CHECK_ROUTES=1 app python -m pytest -qs --cov=app --cov-report=term --cov-fail-under=90
docker compose exec -e BASE_URL=http://localhost:8000 app python -m pytest -q examples/test_e2e.py
```
Первый набор использует временную SQLite, отключает Redis и проверяет все 16 маршрутов (включая health). Второй проверяет живой HTTP-сервер, Redis Pub/Sub, содержимое ключа и TTL. E2E создаёт отдельного тестового пользователя, удаляет его задачи и категорию; аккаунт остаётся в базе.

## Запуск без Docker (для разработки)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```
Без REDIS_URL события не публикуются. Для локального запуска секрет можно задать через `$env:JWT_SECRET_KEY = 'вставьте_64_символа_из_генератора'`; иначе генерируется временный секрет на процесс.

## Архитектура

`api` - маршруты и зависимости; `schemas` - Pydantic; `services` - бизнес-логика; `models` - ORM; `db` - подключение; `core` - безопасность и события. Все прикладные HTTP-эндпоинты async def. Синхронные SQLAlchemy-сессии и Argon2 выполняются в пуле потоков через run_in_threadpool, чтобы не блокировать цикл событий; отдельная сессия на операцию. Это осознанная адаптация синхронного примера преподавателя, не AsyncSession. Redis использует асинхронный клиент.

Таблицы: users (логин уникален), categories (уникальное имя в пределах пользователя), tasks (владелец, заголовок, описание, приоритет, дедлайн, фактическая длительность), task_categories (связь задачи с категорией), refresh_tokens (хеш токена, пользователь, срок действия). Категория и пользователь хранятся отдельно, вычисляемый прогноз не сохраняется. Принадлежность категории проверяется сервисом. Пароли хешируются Argon2; SQLAlchemy параметризует запросы; доступ к чужим объектам возвращает 404.

Основа: `rest_api_fastapi_example` (SQLAlchemy, CRUD, тесты), `fastapi/apirouter.py` (маршрутизация), `fastapi_pedantic/app/main.py` (валидация), `authn_authz_test/authn_jwt.py` и `argon2_salt.py` (JWT и хеширование), `Vebinar_9_Asinkhronnost_v_Python.ipynb` (асинхронность). Дополнительные темы и внешнее API не реализованы, так как необязательны.

## Как устроена база

Миграция 0002 переносит необязательную категорию в task_categories. Первичный ключ task_id допускает одну категорию на задачу. При удалении категории каскадно удаляется только связь. Для каждой задачи с указанной длительностью completed равен true. SQLAlchemy вычисляет оба поля при чтении. Перед обновлением существующей базы сделайте резервную копию.

## Повторная проверка

~~~sh
docker compose exec app alembic current
docker compose exec app alembic check
docker compose exec app python -m pytest -q tests/test_migration.py
~~~

Ожидается версия 0002 (head). Для проверки стиля в виртуальном окружении установите Ruff командой python -m pip install ruff и выполните ruff check и ruff format --check. Для первого запуска на Linux или macOS создайте .env в корне проекта следующей командой, только если файла ещё нет.

~~~sh
python3 -c "import secrets; open('.env','x').write('JWT_SECRET_KEY='+secrets.token_hex(32))"
docker compose up --build -d
~~~

Проверка готовности доступна по адресу http://127.0.0.1:8000/health. Переменные из .env читает Compose. Для запуска напрямую через Uvicorn задайте переменные в терминале. Не используйте учебные пароли для реальных аккаунтов.
