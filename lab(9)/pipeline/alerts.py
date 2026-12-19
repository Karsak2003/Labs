"""
Модуль алертов.
Учебный стенд: алерты пишутся в структурированный лог (P1=ERROR, P2=WARNING, P3=INFO).
В продакшне здесь был бы webhook в Telegram/Slack — оговорённое ограничение.
"""

import logging
from typing import Any

from pipeline.io import setup_logger

logger = setup_logger("pipeline.alerts")

# Атрибуты LogRecord, которые нельзя перекрывать через extra=
# (иначе logging падает: KeyError "Attempt to overwrite 'message' in LogRecord")
_RESERVED_ATTRS = set(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__
) | {"message", "asctime", "taskName"}


def _safe_extra(payload: dict[str, Any]) -> dict[str, Any]:
    """Конфликтующие ключи получают префикс ctx_, чтобы алерт не падал сам."""
    return {
        (f"ctx_{k}" if k in _RESERVED_ATTRS else k): v
        for k, v in payload.items()
    }


def send_alert(level: str, message: str, run_id: str, task: str,
               details: dict[str, Any] | None = None) -> None:
    log_fn = {"P1": logger.error, "P2": logger.warning, "P3": logger.info}.get(
        level, logger.warning
    )
    payload = {
        "alert_level": level,
        "run_id": run_id,
        "task": task,
        "alert_message": message,
        **(details or {}),
    }
    log_fn(f"🚨 ALERT [{level}]: {message}", extra=_safe_extra(payload))


def alert_on_failure(run_id: str, task: str, error: Exception) -> None:
    send_alert("P1", f"Задача '{task}' упала: {type(error).__name__}: {error}",
               run_id, task, {"error_type": type(error).__name__})


def alert_on_empty_result(run_id: str, task: str, rows_count: int) -> None:
    send_alert("P2", f"Задача '{task}' вернула 0 записей",
               run_id, task, {"rows_count": rows_count})


def alert_on_high_quarantine(run_id: str, task: str, ratio: float, threshold: float) -> None:
    send_alert("P2", f"Доля карантина в '{task}': {ratio:.1%} (порог {threshold:.1%})",
               run_id, task, {"quarantine_ratio": ratio, "threshold": threshold})


def alert_on_low_rows(run_id: str, task: str, rows_count: int, threshold: int) -> None:
    send_alert("P2", f"Задача '{task}' вернула {rows_count} строк (порог {threshold})",
               run_id, task, {"rows_count": rows_count, "threshold": threshold})