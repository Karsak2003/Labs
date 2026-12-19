### Тест идемпотентности

```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "import sqlite3; c=sqlite3.connect('/opt/airflow/data/mart/pipeline.db'); print('articles:', c.execute('SELECT COUNT(*) FROM articles').fetchone()[0])"
articles: 60
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "from pipeline.load import load; load(run_id='20261219T160223')"                                                          
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u0421\u0442\u0430\u0440\u0442 \u0437\u0430\u0434\u0430\u0447\u0438 load", "run_id": "20261219T160223"}
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u0417\u0430\u0433\u0440\u0443\u0436\u0435\u043d\u044b mart-\u0434\u0430\u043d\u043d\u044b\u0435", "run_id": "20261219T160223", "rows_in": 60}
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u041a\u043e\u043b\u043e\u043d\u043a\u0438 \u043e\u0442\u0444\u0438\u043b\u044c\u0442\u0440\u043e\u0432\u0430\u043d\u044b", "columns": ["title", "text_clean", "url", "date", "word_count", "lemma_count", "top_lemmas", "collected_at", "loaded_at"], "rows_to_upsert": 60, "dupes_dropped": 0}
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u0417\u0430\u0433\u0440\u0443\u0437\u043a\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430", "run_id": "20261219T160223", "rows_in": 60, "rows_upserted": 60, "rows_inserted": 0, "rows_updated": 60, "db_rows_before": 60, "db_rows_after": 60}
```

### остальные эксперименты со сбоями

#### удалить колонку из входа

```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "import pandas as pd; df = pd.read_csv('/opt/airflow/data/raw/raw_20261219T140744.csv'); df = df.drop(columns=['url']); df.to_csv('/opt/airflow/data/raw/raw_exp1.csv', index=False)"
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "from pipeline.clean import clean; clean(run_id='exp1')"
{"name": "pipeline.clean", "message": "Старт задачи clean", "run_id": "exp1", "timestamp": "2026-12-19T16:59:05", "level": "INFO"}
{"name": "pipeline.clean", "message": "Загружены raw-данные", "rows_in": 60, "timestamp": "2026-12-19T16:59:05", "level": "INFO"}
{"name": "pipeline.clean", "message": "Валидация staging завершена", "rows_in": 60, "rows_valid": 0, "rows_quarantined": 60, "timestamp": "2026-12-19T16:59:06", "level": "INFO"}
{"name": "pipeline.alerts", "message": "🚨 ALERT [P2]: Задача 'clean' вернула 0 записей", "alert_level": "P2", "run_id": "exp1", "task": "clean", "alert_message": "Задача 'clean' вернула 0 записей", "rows_count": 0, "timestamp": "2026-12-19T16:59:06", "level": "WARNING"}
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/opt/airflow/pipeline/clean.py", line 85, in clean
    raise RuntimeError("После очистки не осталось валидных записей")
RuntimeError: После очистки не осталось валидных записей
```

#### timeout 1 секунда

Происходят постоянные перезагрузки
![alt text](image-3.png) 

#### отключить сеть

Перезагрузки:
![alt text](image.png)
По графику видно что с момента подения интернета 16:27 до его появления 16:30
![alt text](image-2.png)

#### пустой файл

```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "import pandas as pd; df = pd.read_csv('/opt/airflow/data/mart/mart_20261219T140744.csv'); df.head(0).to_csv('/opt/airflow/data/mart/mart_exp5.csv', index=False)"
```
```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "from pipeline.load import load; load(run_id='exp5')"
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u0421\u0442\u0430\u0440\u0442 \u0437\u0430\u0434\u0430\u0447\u0438 load", "run_id": "exp5"}
{"timestamp": null, "level": null, "name": "pipeline.load", "message": "\u0417\u0430\u0433\u0440\u0443\u0436\u0435\u043d\u044b mart-\u0434\u0430\u043d\u043d\u044b\u0435", "run_id": "exp5", "rows_in": 0}
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/opt/airflow/pipeline/load.py", line 95, in load
    alert_on_empty_result(run_id, "load", 0)
  File "/opt/airflow/pipeline/alerts.py", line 60, in alert_on_empty_result
    send_alert(
  File "/opt/airflow/pipeline/alerts.py", line 44, in send_alert
    log_fn(f"🚨 ALERT [{level}]: {message}", extra=payload)
  File "/usr/local/lib/python3.11/logging/__init__.py", line 1501, in warning
    self._log(WARNING, msg, args, **kwargs)
  File "/usr/local/lib/python3.11/logging/__init__.py", line 1632, in _log
    record = self.makeRecord(self.name, level, fn, lno, msg, args,
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.11/logging/__init__.py", line 1606, in makeRecord
    raise KeyError("Attempt to overwrite %r in LogRecord" % key)
KeyError: "Attempt to overwrite 'message' in LogRecord"
```

#### подменить тип

```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "import pandas as pd; from pipeline.schemas import MART_SCHEMA; df = pd.read_csv('/opt/airflow/data/mart/mart_20261219T140744.csv'); df.loc[0,'word_count']='много'; MART_SCHEMA.validate(df)"
<string>:1: FutureWarning: Setting an item of incompatible dtype is deprecated and will raise an error in a future version of pandas. Value 'много' has dtype incompatible with int64, please explicitly cast to a compatible dtype first.
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/api/pandas/container.py", line 126, in validate
    return self._validate(
           ^^^^^^^^^^^^^^^
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/api/pandas/container.py", line 155, in _validate
    return self.get_backend(check_obj).validate(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/backends/pandas/container.py", line 90, in validate
    error_handler.collect_errors(exc.schema_errors)
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/api/base/error_handler.py", line 95, in collect_errors
    self.collect_error(
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/api/base/error_handler.py", line 54, in collect_error
    raise schema_error from original_exc
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/backends/pandas/container.py", line 631, in _try_coercion
    return coerce_fn(obj)
           ^^^^^^^^^^^^^^
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/api/dataframe/components.py", line 131, in coerce_dtype
    return self.get_backend(check_obj).coerce_dtype(check_obj, schema=self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/backends/pandas/components.py", line 211, in coerce_dtype
    return super(ColumnBackend, self).coerce_dtype(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/airflow/.local/lib/python3.11/site-packages/pandera/backends/pandas/array.py", line 173, in coerce_dtype
    raise SchemaError(
pandera.errors.SchemaError: Error while coercing 'word_count' to type int64: Could not coerce <class 'pandas.core.series.Series'> data_container into type int64:
   index failure_case
0      0        много
```

#### часть записей битая 

```bash
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "import pandas as pd; df = pd.read_csv('/opt/airflow/data/raw/raw_20261219T140744.csv'); df.loc[[0,1],'url']='not-a-url'; df.to_csv('/opt/airflow/data/raw/raw_exp7.csv', index=False)"
```
```bash                                                                                                                                                             
(.venv) (base) PS E:\Study\Master's\WEB-DATE\Labs\lab(9)> docker compose exec airflow python -c "from pipeline.clean import clean; clean(run_id='exp7')"
{"timestamp": null, "level": null, "name": "pipeline.clean", "message": "\u0421\u0442\u0430\u0440\u0442 \u0437\u0430\u0434\u0430\u0447\u0438 clean", "run_id": "exp7"}
{"timestamp": null, "level": null, "name": "pipeline.clean", "message": "\u0417\u0430\u0433\u0440\u0443\u0436\u0435\u043d\u044b raw-\u0434\u0430\u043d\u043d\u044b\u0435", "rows_in": 60}
{"timestamp": null, "level": null, "name": "pipeline.clean", "message": "\u0412\u0430\u043b\u0438\u0434\u0430\u0446\u0438\u044f staging \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430", "rows_in": 60, "rows_valid": 58, "rows_quarantined": 2}
{"timestamp": null, "level": null, "name": "pipeline.clean", "message": "\u0417\u0430\u0434\u0430\u0447\u0430 clean \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430", "run_id": "exp7", "rows_out": 58}
```