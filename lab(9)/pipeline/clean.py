"""
Задача 2: очистка данных.
Использует наработки из практики 4 (ftfy, нормализация пробелов).
"""

import re
from datetime import datetime
from pathlib import Path

import ftfy
import pandas as pd

from pipeline.alerts import alert_on_empty_result
from pipeline.io import (
    generate_run_id,
    load_config,
    load_raw,
    save_staging,
    setup_logger,
)
from pipeline.schemas import validate_or_quarantine

logger = setup_logger("pipeline.clean")


def clean_text(text: str) -> str:
    """Очищает один текст."""
    if not isinstance(text, str) or not text:
        return ""
    # Исправление битых кодировок (мохибейк)
    text = ftfy.fix_text(text)
    # Схлопывание пробелов, табов, переносов
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean(run_id: str | None = None, config_path: str = "config.yaml") -> str:
    """
    Главная функция задачи clean.
    Принимает run_id от collect, возвращает тот же run_id.
    """
    cfg = load_config(config_path)
    run_id = run_id or generate_run_id()
    raw_dir = cfg["storage"]["raw_dir"]
    staging_dir = cfg["storage"]["staging_dir"]
    quarantine_dir = cfg["storage"]["quarantine_dir"]

    logger.info(f"Старт задачи clean", extra={"run_id": run_id})

    # Загружаем сырые данные
    raw_df = load_raw(raw_dir, run_id)
    logger.info("Загружены raw-данные", extra={"rows_in": len(raw_df)})

    if raw_df.empty:
        alert_on_empty_result(run_id, "clean", 0)
        raise RuntimeError("Нет данных для очистки")

    # Очистка
    cleaned_df = raw_df.copy()
    cleaned_df["text_clean"] = cleaned_df["text"].apply(clean_text)
    cleaned_df["title"] = cleaned_df["title"].apply(clean_text)
    cleaned_df["cleaned_at"] = datetime.utcnow().isoformat()

    # Валидация схемы + карантин
    quarantine_path = str(Path(quarantine_dir) / f"quarantine_{run_id}_clean.csv")
    from pipeline.schemas import STAGING_SCHEMA
    valid_df, invalid_df = validate_or_quarantine(
        cleaned_df,
        schema=STAGING_SCHEMA,
        quarantine_path=quarantine_path,
        task_name="clean",
    )

    logger.info(
        "Валидация staging завершена",
        extra={
            "rows_in": len(cleaned_df),
            "rows_valid": len(valid_df),
            "rows_quarantined": len(invalid_df),
        },
    )

    if valid_df.empty:
        alert_on_empty_result(run_id, "clean", 0)
        raise RuntimeError("После очистки не осталось валидных записей")

    # Сохраняем в staging (идемпотентно: перезаписываем файл)
    save_staging(valid_df, staging_dir, run_id)

    logger.info(
        "Задача clean завершена",
        extra={"run_id": run_id, "rows_out": len(valid_df)},
    )

    return run_id


if __name__ == "__main__":
    clean()