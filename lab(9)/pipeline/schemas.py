"""
Контракты данных для пайплайна.
Определяют, какие поля обязательны, типы, диапазоны.
Проверяются на входе и выходе каждой задачи.
"""

from datetime import datetime
from typing import Any

import pandas as pd
import pandera as pa
from pandera import Column, Check, DataFrameSchema


# ============================================================
# Схема сырых данных (после сбора)
# ============================================================
RAW_SCHEMA = DataFrameSchema(
    {
        "title": Column(str, Check.str_length(1, 500), nullable=False),
        "text": Column(str, Check.str_length(10, 50000), nullable=False),
        "url": Column(str, Check.str_matches(r"^https?://"), nullable=False, unique=True),
        "date": Column(str, nullable=True),
        "collected_at": Column(str, nullable=False),
    },
    strict=False,
    coerce=True,
)


# ============================================================
# Схема очищенных данных (после clean)
# ============================================================
STAGING_SCHEMA = DataFrameSchema(
    {
        "title": Column(str, Check.str_length(1, 500), nullable=False),
        "text": Column(str, Check.str_length(10, 50000), nullable=False),
        "text_clean": Column(str, Check.str_length(10, 50000), nullable=False),
        "url": Column(str, Check.str_matches(r"^https?://"), nullable=False, unique=True),
        "date": Column(str, nullable=True),
        "collected_at": Column(str, nullable=False),
        "cleaned_at": Column(str, nullable=False),
    },
    strict=False,
    coerce=True,
)


# ============================================================
# Схема витрины (после enrich + load)
# ============================================================
MART_SCHEMA = DataFrameSchema(
    {
        "id": Column(int, nullable=False, unique=True),
        "title": Column(str, Check.str_length(1, 500), nullable=False),
        "text_clean": Column(str, Check.str_length(10, 50000), nullable=False),
        "url": Column(str, Check.str_matches(r"^https?://"), nullable=False, unique=True),
        "date": Column(str, nullable=True),
        "word_count": Column(int, Check.ge(0), nullable=False),
        "lemma_count": Column(int, Check.ge(0), nullable=False),
        "top_lemmas": Column(str, nullable=True),
        "collected_at": Column(str, nullable=False),
        "loaded_at": Column(str, nullable=False),
    },
    strict=False,
    coerce=True,
)


def validate_or_quarantine(
    df: pd.DataFrame,
    schema: DataFrameSchema,
    quarantine_path: str,
    task_name: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Валидирует DataFrame по схеме.
    Битые записи отправляет в карантин, хорошие возвращает.

    Returns:
        (valid_df, invalid_df)
    """
    valid_rows = []
    invalid_rows = []

    for idx, row in df.iterrows():
        try:
            schema.validate(row.to_frame().T)
            valid_rows.append(row)
        except Exception as e:
            invalid_rows.append({
                **row.to_dict(),
                "_quarantine_reason": str(e)[:500],
                "_quarantine_task": task_name,
                "_quarantine_at": datetime.utcnow().isoformat(),
            })

    valid_df = pd.DataFrame(valid_rows) if valid_rows else pd.DataFrame()
    invalid_df = pd.DataFrame(invalid_rows) if invalid_rows else pd.DataFrame()

    if not invalid_df.empty:
        import os
        os.makedirs(os.path.dirname(quarantine_path) or ".", exist_ok=True)
        # Дописываем в карантин (не перезаписываем!)
        write_header = not os.path.exists(quarantine_path) or os.path.getsize(quarantine_path) == 0
        invalid_df.to_csv(
            quarantine_path,
            mode="a",
            header=write_header,
            index=False,
            encoding="utf-8",
        )

    return valid_df, invalid_df