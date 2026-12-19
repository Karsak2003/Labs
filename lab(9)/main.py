from pipeline.collect import collect
from pipeline.clean import clean
from pipeline.enrich import enrich
from pipeline.load import load
from pipeline.report import report
from pipeline.io import generate_run_id

# run_id = generate_run_id()
run_id = "20261219T142458"
print(f'Run ID: {run_id}')
collect(run_id=run_id)
clean(run_id=run_id)
enrich(run_id=run_id)
load(run_id=run_id)
report(run_id=run_id)
print('✅ Пайплайн завершён')