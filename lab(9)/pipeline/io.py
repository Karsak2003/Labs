"""
Утилиты для работы с файлами и конфигурацией.

Все относительные пути разрешаются от КОРНЯ ПРОЕКТА (папки с pipeline/),
а не от текущей рабочей директории: Airflow запускает задачи из своего cwd,
поэтому open("config.yaml") в задаче падает с FileNotFoundError.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from pythonjsonlogger import jsonlogger

# Корень проекта: .../pipeline/io.py -> на уровень вверх
# В контейнере: /opt/airflow/pipeline/io.py -> /opt/airflow
# Локально:     lab(9)/pipeline/io.py     -> lab(9)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_path(path: str | Path) -> Path:
    """Относительный путь -> абсолютный от корня проекта."""
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


# ============================================================
# Конфигурация
# ============================================================
def load_config(config_path: str = "config.yaml") -> dict:
    """
    Загружает YAML-конфиг.
    Все пути в разделе storage делает абсолютными — чтобы данные
    всегда писались в примонтированный том /opt/airflow/data,
    независимо от cwd процесса задачи.
    """
    cfg_file = resolve_path(config_path)

    if cfg_file.is_dir():
        raise IsADirectoryError(
            f"{cfg_file} — это папка, а не файл. Docker создал её вместо файла "
            f"при первом запуске. Удалите папку на хосте, создайте файл config.yaml "
            f"и перезапустите: docker compose down && docker compose up -d"
        )
    if not cfg_file.exists():
        raise FileNotFoundError(
            f"Конфиг не найден: {cfg_file}. Проверьте, что config.yaml лежит "
            f"в корне проекта и примонтирован как /opt/airflow/config.yaml"
        )

    with open(cfg_file, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    for key, value in cfg.get("storage", {}).items():
        cfg["storage"][key] = str(resolve_path(value))

    return cfg


# ============================================================
# Структурированное логирование (JSON)
# ============================================================
def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
            rename_fields={"asctime": "timestamp", "levelname": "level"},
            json_ensure_ascii=False,   # русский текст читаемый, не \u0421...
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


# ============================================================
# Чтение/запись данных
# ============================================================
def save_raw(df: pd.DataFrame, raw_dir: str, run_id: str) -> Path:
    path = resolve_path(raw_dir) / f"raw_{run_id}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    return path


def load_raw(raw_dir: str, run_id: str) -> pd.DataFrame:
    return pd.read_csv(resolve_path(raw_dir) / f"raw_{run_id}.csv", encoding="utf-8")


def save_staging(df: pd.DataFrame, staging_dir: str, run_id: str) -> Path:
    path = resolve_path(staging_dir) / f"staging_{run_id}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    return path


def load_staging(staging_dir: str, run_id: str) -> pd.DataFrame:
    return pd.read_csv(resolve_path(staging_dir) / f"staging_{run_id}.csv", encoding="utf-8")


def save_metrics(metrics: dict[str, Any], mart_dir: str, run_id: str) -> Path:
    path = resolve_path(mart_dir) / f"metrics_{run_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2, default=str)
    return path


def generate_run_id() -> str:
    return datetime.utcnow().strftime("%Y%m%dT%H%M%S")