# Практика 9: Сквозной пайплайн в Docker Compose

Production-ready пайплайн сбора и обработки новостей с Habr.com, упакованный в Docker Compose с Airflow в качестве оркестратора.

## 🎯 Цель работы

Собрать end-to-end пайплайн из наработок предыдущих практик:
- **Сбор** (практика 2/5): `requests` + `BeautifulSoup`
- **Очистка** (практика 4): `ftfy` + нормализация пробелов
- **Обогащение** (практика 5): `pymorphy3` (лемматизация)
- **Загрузка**: SQLite с UPSERT (идемпотентность)
- **Отчёт**: метрики по всем слоям

## 🏗️ Архитектура

```
┌──────────────────────────────────────────────────────────────┐
│  DAG: habr_news_pipeline (Airflow)                          │
│  Расписание: 0 3 * * * (ежедневно в 03:00)                  │
└──────────────────────────────────────────────────────────────┘
                            │
    ┌───────────┬───────────┼───────────┬───────────┐
    ▼           ▼           ▼           ▼           ▼
┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
│ collect│→│ clean  │→│ enrich │→│  load  │→│ report │
└────────┘ └────────┘ └────────┘ └────────┘ └────────┘
    │           │           │           │           │
    ▼           ▼           ▼           ▼           ▼
 data/raw  data/staging  data/mart    SQLite     data/mart/
                                          report_*.txt
```

## 🛠️ Стек технологий

| Компонент | Технология | Назначение |
|-----------|------------|------------|
| Оркестратор | Apache Airflow 2.10.3 | DAG, расписание, retries |
| Упаковка | Docker + Docker Compose | Воспроизводимость окружения |
| Сбор | requests + BeautifulSoup4 | HTTP-клиент и HTML-парсер |
| Очистка | ftfy | Исправление битых кодировок |
| NLP | pymorphy3 + razdel | Лемматизация русского текста |
| Данные | pandas + pandera | Обработка и контракты данных |
| Хранилище | SQLite | Локальная БД с UPSERT |
| Тесты | pytest | Юнит-тесты на парсеры и схемы |
| Логи | python-json-logger | Структурированные JSON-логи |

## 📋 Требования

- Docker 20.10+
- Docker Compose 2.0+
- 2 GB RAM минимум

## 🚀 Быстрый старт

### 1. Клонирование и подготовка

```bash
cd lab\(9\)
cp .env.example .env
```

### 2. Запуск в Docker Compose

```bash
# Сборка образа и запуск сервисов
docker compose up -d --build

# Инициализация Airflow (создаст админа admin/admin)
docker compose up airflow-init

# Проверка статуса
docker compose ps
```

### 3. Доступ к веб-интерфейсу Airflow

Откройте http://localhost:8080
- Логин: `admin`
- Пароль: `admin`

### 4. Ручной запуск DAG

В веб-интерфейсе Airflow:
1. Найдите DAG `habr_news_pipeline`
2. Нажмите кнопку ▶️ (Trigger DAG)
3. Дождитесь завершения (~2-3 минуты)

### 5. Альтернатива: запуск без Airflow (для теста)

```bash
docker compose --profile test run --rm pipeline-run
```

### 6. Остановка

```bash
docker compose down
```

## 📂 Структура проекта

```
lab(9)/
├── docker-compose.yml          # Оркестрация сервисов
├── Dockerfile                  # Образ пайплайна
├── requirements.txt            # Python-зависимости
├── .env.example                # Шаблон переменных окружения
├── .dockerignore               # Исключения для Docker
├── config.yaml                 # Конфигурация пайплайна
├── README.md                   # Этот файл
├── REPORT.md                   # Отчёт с экспериментами
├── dags/
│   └── daily_pipeline.py       # DAG (только описание порядка)
├── pipeline/
│   ├── __init__.py
│   ├── collect.py              # Задача 1: сбор
│   ├── clean.py                # Задача 2: очистка
│   ├── enrich.py               # Задача 3: обогащение
│   ├── load.py                 # Задача 4: загрузка (UPSERT)
│   ├── report.py               # Задача 5: отчёт
│   ├── schemas.py              # Контракты данных (pandera)
│   ├── io.py                   # Утилиты ввода-вывода
│   └── alerts.py               # Алерты
├── tests/
│   ├── test_clean.py           # Тесты очистки
│   └── test_schemas.py         # Тесты контрактов
└── data/
    ├── raw/                    # Сырые данные (неизменяемые)
    ├── staging/                # Очищенные
    ├── mart/                   # Витрины + отчёты
    └── quarantine/             # Битые записи
```

## 🔒 Надёжность

### Идемпотентность

- **raw/staging/mart**: файлы перезаписываются по `run_id`
- **SQLite**: `INSERT ... ON CONFLICT(url) DO UPDATE` — повторный запуск не создаёт дубликатов
- **Проверка**: запустите пайплайн дважды подряд — число строк в БД не изменится

### Валидация схем

Каждая задача проверяет данные через `pandera`:
- `RAW_SCHEMA` — после сбора
- `STAGING_SCHEMA` — после очистки
- `MART_SCHEMA` — после обогащения

Битые записи попадают в `data/quarantine/` с указанием причины.

### Ретраи

В DAG настроено:
```python
default_args = {
    "retries": 3,
    "retry_delay": timedelta(minutes=1),
    "execution_timeout": timedelta(minutes=30),
}
```

## 👁️ Наблюдаемость

### Структурированные логи

Все задачи пишут JSON-логи:
```json
{
  "timestamp": "2026-12-19T03:00:15",
  "level": "INFO",
  "name": "pipeline.collect",
  "message": "Задача collect завершена",
  "run_id": "20261219T030000",
  "rows_out": 60
}
```

### Метрики

После каждого прогона в `data/mart/metrics_<run_id>.json`:
- Число строк на каждом слое (raw/staging/mart)
- Число записей в БД
- Средняя длина текста
- Доля карантина
- Итоговое качество (`mart_rows / raw_rows`)

### Алерты

Модуль `pipeline/alerts.py` отправляет алерты трёх уровней:
- **P1** (критично): падение задачи
- **P2** (важно): пустой результат, высокий карантин, мало строк
- **P3** (шум): информационные события

В учебном проекте алерты пишутся в лог. В продакшне здесь был бы webhook в Telegram/Slack.

## 🧪 Проверка сбоями

См. `REPORT.md` §6 — таблица с 6 экспериментами по искусственному разрушению пайплайна.

## 📊 Результаты прогона

После успешного прогона в `data/` появятся:
```
data/
├── raw/raw_<run_id>.csv
├── staging/staging_<run_id>.csv
├── mart/mart_<run_id>.csv
├── mart/metrics_<run_id>.json
├── mart/report_<run_id>.txt
└── quarantine/quarantine_<run_id>_*.csv  (если были битые записи)
```
