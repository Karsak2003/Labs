"""
Задача 4: идемпотентная загрузка в SQLite.

Идентичность статьи = естественный ключ url.
Суррогатный id назначает сама БД (INTEGER PRIMARY KEY) и НЕ приходит из данных:
иначе повторный прогон с другим порядком строк столкнётся с UNIQUE по id.
"""

import sqlite3
from datetime import datetime

import pandas as pd

from pipeline.alerts import alert_on_empty_result
from pipeline.io import generate_run_id, load_config, resolve_path, setup_logger

logger = setup_logger("pipeline.load")


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY,            -- назначает SQLite, не данные
    title TEXT NOT NULL,
    text_clean TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,          -- естественный ключ
    date TEXT,
    word_count INTEGER NOT NULL,
    lemma_count INTEGER NOT NULL,
    top_lemmas TEXT,
    collected_at TEXT NOT NULL,
    loaded_at TEXT NOT NULL
);
"""

# Журнал прогонов — третий приём идемпотентности из лекции
CREATE_RUNS_SQL = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id TEXT PRIMARY KEY,
    loaded_at TEXT NOT NULL,
    rows_in INTEGER NOT NULL,
    rows_inserted INTEGER NOT NULL,
    rows_updated INTEGER NOT NULL
);
"""

# id в списке НЕТ намеренно — его назначает БД
COLUMNS = [
    "title", "text_clean", "url", "date",
    "word_count", "lemma_count", "top_lemmas",
    "collected_at", "loaded_at",
]

UPSERT_SQL = f"""
INSERT INTO articles ({", ".join(COLUMNS)})
VALUES ({", ".join(["?"] * len(COLUMNS))})
ON CONFLICT(url) DO UPDATE SET
    title        = excluded.title,
    text_clean   = excluded.text_clean,
    date         = excluded.date,
    word_count   = excluded.word_count,
    lemma_count  = excluded.lemma_count,
    top_lemmas   = excluded.top_lemmas,
    collected_at = excluded.collected_at,
    loaded_at    = excluded.loaded_at;
"""

UPSERT_RUN_SQL = """
INSERT INTO pipeline_runs (run_id, loaded_at, rows_in, rows_inserted, rows_updated)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT(run_id) DO UPDATE SET
    loaded_at     = excluded.loaded_at,
    rows_in       = excluded.rows_in,
    rows_inserted = excluded.rows_inserted,
    rows_updated  = excluded.rows_updated;
"""


def load(run_id: str | None = None, config_path: str = "config.yaml") -> str:
    cfg = load_config(config_path)
    run_id = run_id or generate_run_id()
    mart_dir = cfg["storage"]["mart_dir"]
    db_path = resolve_path(cfg["storage"]["database"])

    logger.info("Старт задачи load", extra={"run_id": run_id})

    mart_path = resolve_path(mart_dir) / f"mart_{run_id}.csv"
    if not mart_path.exists():
        raise FileNotFoundError(f"Mart-файл не найден: {mart_path}")

    df = pd.read_csv(mart_path, encoding="utf-8")
    rows_in = len(df)
    logger.info("Загружены mart-данные", extra={"run_id": run_id, "rows_in": rows_in})

    if df.empty:
        alert_on_empty_result(run_id, "load", 0)
        raise RuntimeError("Нет данных для загрузки")

    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise KeyError(f"В mart-файле нет обязательных колонок: {missing}")

    payload = df[COLUMNS].copy()

    # Защита от дублей url внутри одной партии
    before_dedup = len(payload)
    payload = payload.drop_duplicates(subset=["url"], keep="last")
    dupes = before_dedup - len(payload)

    # NaN -> None, иначе в nullable-поля попадут некорректные значения
    payload = payload.astype(object).where(pd.notna(payload), None)
    rows = list(payload.itertuples(index=False, name=None))

    logger.info(
        "Колонки отфильтрованы",
        extra={"columns": COLUMNS, "rows_to_upsert": len(rows), "dupes_dropped": dupes},
    )

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(CREATE_RUNS_SQL)
        conn.commit()

        before = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        conn.executemany(UPSERT_SQL, rows)
        after = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

        inserted = after - before
        updated = len(rows) - inserted

        conn.execute(
            UPSERT_RUN_SQL,
            (run_id, datetime.utcnow().isoformat(), rows_in, inserted, updated),
        )
        conn.commit()
    finally:
        conn.close()

    logger.info(
        "Загрузка завершена",
        extra={
            "run_id": run_id,
            "rows_in": rows_in,
            "rows_upserted": len(rows),
            "rows_inserted": inserted,
            "rows_updated": updated,
            "db_rows_before": before,
            "db_rows_after": after,
        },
    )

    return run_id


if __name__ == "__main__":
    load()