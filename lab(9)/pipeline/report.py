"""
Задача 5: генерация отчёта по прогону.
Собирает метрики всех задач и формирует итоговый отчёт.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from pipeline.io import generate_run_id, load_config, save_metrics, setup_logger

logger = setup_logger("pipeline.report")


def report(run_id: str | None = None, config_path: str = "config.yaml") -> str:
    """
    Главная функция задачи report.
    Формирует итоговый отчёт по прогону.
    """
    cfg = load_config(config_path)
    run_id = run_id or generate_run_id()
    mart_dir = cfg["storage"]["mart_dir"]
    db_path = cfg["storage"]["database"]
    quarantine_dir = cfg["storage"]["quarantine_dir"]

    logger.info(f"Старт задачи report", extra={"run_id": run_id})

    metrics = {
        "run_id": run_id,
        "generated_at": datetime.utcnow().isoformat(),
        "pipeline": cfg["pipeline"]["name"],
        "version": cfg["pipeline"]["version"],
    }

    # 1. Метрики по слоям данных
    raw_path = Path(cfg["storage"]["raw_dir"]) / f"raw_{run_id}.csv"
    staging_path = Path(cfg["storage"]["staging_dir"]) / f"staging_{run_id}.csv"
    mart_path = Path(mart_dir) / f"mart_{run_id}.csv"

    for layer_name, path in [
        ("raw", raw_path),
        ("staging", staging_path),
        ("mart", mart_path),
    ]:
        if path.exists():
            df = pd.read_csv(path, encoding="utf-8")
            metrics[f"{layer_name}_rows"] = len(df)
        else:
            metrics[f"{layer_name}_rows"] = 0

    # 2. Метрики из БД
    if Path(db_path).exists():
        conn = sqlite3.connect(db_path)
        try:
            total_articles = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
            metrics["db_total_articles"] = total_articles

            # Средняя длина текста
            avg_words = conn.execute(
                "SELECT AVG(word_count) FROM articles"
            ).fetchone()[0]
            metrics["db_avg_word_count"] = round(avg_words or 0, 2)
        finally:
            conn.close()

    # 3. Метрики карантина
    quarantine_files = list(Path(quarantine_dir).glob(f"quarantine_{run_id}_*.csv"))
    total_quarantined = 0
    for qf in quarantine_files:
        qdf = pd.read_csv(qf, encoding="utf-8")
        total_quarantined += len(qdf)
    metrics["total_quarantined"] = total_quarantined

    # 4. Итоговая оценка качества
    if metrics["raw_rows"] > 0:
        metrics["quality_ratio"] = round(
            metrics["mart_rows"] / metrics["raw_rows"], 3
        )
    else:
        metrics["quality_ratio"] = 0.0

    # Сохраняем метрики
    save_metrics(metrics, mart_dir, run_id)

    # 5. Формируем текстовый отчёт
    report_text = f"""
{'='*60}
ОТЧЁТ ПО ПРОГОНУ ПАПЛАЙНА
{'='*60}
Run ID:         {run_id}
Пайплайн:       {metrics['pipeline']} v{metrics['version']}
Сгенерирован:   {metrics['generated_at']}

СЛОИ ДАННЫХ:
  • raw:        {metrics['raw_rows']} строк
  • staging:    {metrics['staging_rows']} строк
  • mart:       {metrics['mart_rows']} строк

БАЗА ДАННЫХ:
  • Всего статей: {metrics.get('db_total_articles', 0)}
  • Средняя длина: {metrics.get('db_avg_word_count', 0)} слов

КАРАНТИН:
  • Отброшено записей: {metrics['total_quarantined']}

КАЧЕСТВО:
  • Доля прошедших: {metrics['quality_ratio']:.1%}
{'='*60}
""".strip()

    print(report_text)

    # Сохраняем текстовый отчёт
    report_path = Path(mart_dir) / f"report_{run_id}.txt"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_text, encoding="utf-8")

    logger.info(
        "Задача report завершена",
        extra={
            "run_id": run_id,
            "raw_rows": metrics["raw_rows"],
            "mart_rows": metrics["mart_rows"],
            "quality_ratio": metrics["quality_ratio"],
        },
    )

    return run_id


if __name__ == "__main__":
    report()