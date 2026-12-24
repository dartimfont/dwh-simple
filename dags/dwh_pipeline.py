from datetime import datetime
from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

from etl import extract_load, transform, validate

def _extract():
    return {
        "orders": extract_load.load_orders(),
        "customers": extract_load.load_customers()
    }

with DAG(
    dag_id="dwh_pipeline",
    description="Simple DWH on anchor model: extract -> transform -> validate",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    default_args={"owner": "pet-project", "retries": 1, "retry_delay": 60},
    tags=["dwh", "anchor-model", "pet"]
) as dag:
    t_extract = PythonOperator(
        task_id="extract_load", python_callable=_extract,
        doc_md="Загружает csv в staging.*_raw",
    )
    t_transform = PythonOperator(
        task_id="transform", python_callable=transform.main,
        doc_md="Чистка + сборка якорной модели",
    )
    t_validate = PythonOperator(
        task_id="validate", python_callable=validate.run,
        doc_md="Проверка качества: дубли, интервалы",
    )
    t_extract >> t_transform >> t_validate