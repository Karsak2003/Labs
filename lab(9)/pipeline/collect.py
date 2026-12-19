"""
Задача 1: сбор новостей с Habr.com.
Использует наработки из практики 2/5.
"""

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

from pipeline.alerts import alert_on_empty_result, alert_on_low_rows
from pipeline.io import generate_run_id, load_config, save_raw, setup_logger
from pipeline.schemas import validate_or_quarantine

logger = setup_logger("pipeline.collect")


def collect_from_source(source_cfg: dict) -> pd.DataFrame:
    """Собирает новости с одного источника."""
    articles = []
    url_template = source_cfg["url"]
    pages = source_cfg["pages"]
    delay = source_cfg.get("delay_seconds", 1.0)
    timeout = source_cfg.get("timeout_seconds", 15)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0.0.0 Safari/537.36"
    }

    for page in range(1, pages + 1):
        url = url_template.format(page=page)
        logger.info(f"Загрузка страницы {page}/{pages}: {url}")

        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.warning(f"Ошибка загрузки {url}: {e}")
            continue

        soup = BeautifulSoup(resp.text, "lxml")
        blocks = soup.find_all("article", class_="tm-articles-list__item")

        for block in blocks:
            title_tag = block.find("a", class_="tm-title__link")
            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            article_url = title_tag.get("href", "")
            if not article_url.startswith("http"):
                article_url = "https://habr.com" + article_url

            date_tag = block.find("time")
            date = date_tag.get("datetime", "") if date_tag else ""

            summary_tag = block.find("div", class_="article-formatted")
            summary = summary_tag.get_text(strip=True) if summary_tag else title

            articles.append({
                "title": title,
                "text": summary,
                "url": article_url,
                "date": date,
                "collected_at": datetime.utcnow().isoformat(),
            })

        time.sleep(delay)

    df = pd.DataFrame(articles)
    if not df.empty:
        df = df.drop_duplicates(subset=["url"])
    return df


def collect(run_id: str | None = None, config_path: str = "config.yaml") -> str:
    """
    Главная функция задачи collect.
    Возвращает run_id для передачи в следующие задачи.
    """
    cfg = load_config(config_path)
    run_id = run_id or generate_run_id()
    raw_dir = cfg["storage"]["raw_dir"]
    quarantine_dir = cfg["storage"]["quarantine_dir"]
    thresholds = cfg["thresholds"]

    logger.info(f"Старт задачи collect", extra={"run_id": run_id})

    all_articles = []
    for source in cfg["sources"]:
        df = collect_from_source(source)
        logger.info(
            f"Собрано из {source['name']}",
            extra={"rows": len(df), "source": source["name"]},
        )
        all_articles.append(df)

    raw_df = pd.concat(all_articles, ignore_index=True) if all_articles else pd.DataFrame()

    if raw_df.empty:
        alert_on_empty_result(run_id, "collect", 0)
        raise RuntimeError("Не удалось собрать ни одной статьи")

    # Валидация схемы + карантин
    quarantine_path = str(Path(quarantine_dir) / f"quarantine_{run_id}_collect.csv")
    valid_df, invalid_df = validate_or_quarantine(
        raw_df, 
        schema=__import__("pipeline.schemas", fromlist=["RAW_SCHEMA"]).RAW_SCHEMA,
        quarantine_path=quarantine_path,
        task_name="collect",
    )

    logger.info(
        "Валидация raw завершена",
        extra={
            "rows_in": len(raw_df),
            "rows_valid": len(valid_df),
            "rows_quarantined": len(invalid_df),
        },
    )

    if len(invalid_df) > 0 and len(invalid_df) / max(len(raw_df), 1) > thresholds["max_quarantine_ratio"]:
        alert_on_high_quarantine(
            run_id, "collect",
            len(invalid_df) / len(raw_df),
            thresholds["max_quarantine_ratio"],
        )

    # Сохраняем в raw-слой (идемпотентно: перезаписываем файл с тем же run_id)
    save_raw(valid_df, raw_dir, run_id)

    if len(valid_df) < thresholds["min_rows_alert"]:
        alert_on_low_rows(run_id, "collect", len(valid_df), thresholds["min_rows_alert"])

    logger.info(
        "Задача collect завершена",
        extra={"run_id": run_id, "rows_out": len(valid_df)},
    )

    return run_id


if __name__ == "__main__":
    collect()