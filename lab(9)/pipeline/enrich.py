"""
Задача 3: обогащение данных.
Добавляет лингвистические признаки: число слов, леммы, топ-леммы.
Использует наработки из практики 5 (pymorphy3).
"""

from datetime import datetime
from pathlib import Path

import pandas as pd

from pipeline.alerts import alert_on_empty_result
from pipeline.io import (
    generate_run_id,
    load_config,
    load_staging,
    setup_logger,
)
from pipeline.schemas import validate_or_quarantine

logger = setup_logger("pipeline.enrich")

# Ленивая инициализация морфологии (один экземпляр на все документы)
_morph_analyzer = None


def _get_morph():
    global _morph_analyzer
    if _morph_analyzer is None:
        import pymorphy3
        _morph_analyzer = pymorphy3.MorphAnalyzer()
    return _morph_analyzer


def extract_lemmas(text: str, top_n: int = 10) -> list[str]:
    """Извлекает топ-N значимых лемм из текста."""
    if not text or len(text) < 10:
        return []

    morph = _get_morph()

    # Оставляем только кириллицу
    import re
    text = re.sub(r"[^а-яА-ЯёЁ\s]", " ", text).lower()
    words = text.split()

    # Простые стоп-слова
    stop = {
        "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как",
        "а", "то", "все", "она", "так", "его", "но", "да", "ты", "к",
        "у", "же", "вы", "за", "бы", "по", "это", "для", "чтобы", "есть",
        "который", "его", "её", "их", "мы", "вы", "они", "этот", "тот",
    }

    lemma_freq: dict[str, int] = {}
    for word in words:
        if len(word) < 3 or word in stop:
            continue
        parses = morph.parse(word)
        if not parses:
            continue
        best = parses[0]
        if best.tag.POS in ("NOUN", "ADJF"):
            lemma_freq[best.normal_form] = lemma_freq.get(best.normal_form, 0) + 1

    sorted_lemmas = sorted(lemma_freq.items(), key=lambda x: -x[1])
    return [lemma for lemma, _ in sorted_lemmas[:top_n]]


def enrich(run_id: str | None = None, config_path: str = "config.yaml") -> str:
    """
    Главная функция задачи enrich.
    Добавляет лингвистические признаки к очищенным данным.
    """
    cfg = load_config(config_path)
    run_id = run_id or generate_run_id()
    staging_dir = cfg["storage"]["staging_dir"]
    mart_dir = cfg["storage"]["mart_dir"]
    quarantine_dir = cfg["storage"]["quarantine_dir"]

    logger.info(f"Старт задачи enrich", extra={"run_id": run_id})

    staging_df = load_staging(staging_dir, run_id)
    logger.info("Загружены staging-данные", extra={"rows_in": len(staging_df)})

    if staging_df.empty:
        alert_on_empty_result(run_id, "enrich", 0)
        raise RuntimeError("Нет данных для обогащения")

    # Обогащение
    enriched_df = staging_df.copy()
    enriched_df["word_count"] = enriched_df["text_clean"].apply(
        lambda t: len(t.split()) if isinstance(t, str) else 0
    )
    enriched_df["_lemmas"] = enriched_df["text_clean"].apply(extract_lemmas)
    enriched_df["lemma_count"] = enriched_df["_lemmas"].apply(len)
    enriched_df["top_lemmas"] = enriched_df["_lemmas"].apply(
        lambda lemmas: ", ".join(lemmas[:5])
    )
    enriched_df = enriched_df.drop(columns=["_lemmas"])
    enriched_df["loaded_at"] = datetime.utcnow().isoformat()
    enriched_df["id"] = range(1, len(enriched_df) + 1)
    
        
    # оставляем только колонки витрины (mart)
    mart_columns = [
        "id", "title", "text_clean", "url", "date",
        "word_count", "lemma_count", "top_lemmas",
        "collected_at", "loaded_at"
    ]
    enriched_df = enriched_df[mart_columns].copy()

    # Валидация схемы + карантин
    quarantine_path = str(Path(quarantine_dir) / f"quarantine_{run_id}_enrich.csv")
    from pipeline.schemas import MART_SCHEMA
    valid_df, invalid_df = validate_or_quarantine(
        enriched_df,
        schema=MART_SCHEMA,
        quarantine_path=quarantine_path,
        task_name="enrich",
    )

    logger.info(
        "Валидация mart завершена",
        extra={
            "rows_in": len(enriched_df),
            "rows_valid": len(valid_df),
            "rows_quarantined": len(invalid_df),
        },
    )

    if valid_df.empty:
        alert_on_empty_result(run_id, "enrich", 0)
        raise RuntimeError("После обогащения не осталось валидных записей")

    # Сохраняем в mart-слой (идемпотентно)
    mart_path = Path(mart_dir) / f"mart_{run_id}.csv"
    mart_path.parent.mkdir(parents=True, exist_ok=True)
    valid_df.to_csv(mart_path, index=False, encoding="utf-8")

    logger.info(
        "Задача enrich завершена",
        extra={"run_id": run_id, "rows_out": len(valid_df)},
    )

    return run_id


if __name__ == "__main__":
    enrich()