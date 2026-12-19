"""
DAG пайплайна сбора новостей с Habr.
Только описание порядка задач — вся логика в модулях pipeline/.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from pipeline.collect import collect
from pipeline.clean import clean
from pipeline.enrich import enrich
from pipeline.load import load
from pipeline.report import report


# Общие аргументы для всех задач
default_args = {
    "owner": "data-engineer",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=1),
    "execution_timeout": timedelta(minutes=30),
}


def _generate_run_id(**context):
    """Генерирует run_id и кладёт в XCom для следующих задач."""
    from pipeline.io import generate_run_id
    run_id = generate_run_id()
    context["task_instance"].xcom_push(key="run_id", value=run_id)
    return run_id


def _get_run_id(**context):
    """Получает run_id из XCom."""
    ti = context["task_instance"]
    return ti.xcom_pull(task_ids="generate_run_id", key="run_id")


def _collect(**context):
    run_id = _get_run_id(**context)
    collect(run_id=run_id)


def _clean(**context):
    run_id = _get_run_id(**context)
    clean(run_id=run_id)


def _enrich(**context):
    run_id = _get_run_id(**context)
    enrich(run_id=run_id)


def _load(**context):
    run_id = _get_run_id(**context)
    load(run_id=run_id)


def _report(**context):
    run_id = _get_run_id(**context)
    report(run_id=run_id)


with DAG(
    dag_id="habr_news_pipeline",
    default_args=default_args,
    description="Ежедневный сбор и обработка новостей с Habr.com",
    schedule="0 3 * * *",  # каждый день в 03:00
    start_date=datetime(2026, 1, 1),
    catchup=False,  # ВАЖНО: не пересчитывать прошлые периоды
    tags=["habr", "news", "daily"],
    max_active_runs=1,
) as dag:

    generate_run_id = PythonOperator(
        task_id="generate_run_id",
        python_callable=_generate_run_id,
    )

    collect_task = PythonOperator(
        task_id="collect",
        python_callable=_collect,
    )

    clean_task = PythonOperator(
        task_id="clean",
        python_callable=_clean,
    )

    enrich_task = PythonOperator(
        task_id="enrich",
        python_callable=_enrich,
    )

    load_task = PythonOperator(
        task_id="load",
        python_callable=_load,
    )

    report_task = PythonOperator(
        task_id="report",
        python_callable=_report,
    )

    # Зависимости: строгая последовательность
    generate_run_id >> collect_task >> clean_task >> enrich_task >> load_task >> report_task