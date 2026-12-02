"""Daily job-market pipeline.

collect -> load -> quality_check -> dbt_build -> publish -> snapshot
                                            \\-> source_freshness (warning only)

Each step runs the project CLI inside its own virtualenv (/opt/jobvenv), so dbt and the
pipeline's packages never clash with Airflow's own dependencies.
"""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT = "/opt/jobmarket"
CLI = "/opt/jobvenv/bin/python -m jobmarket"

with DAG(
    dag_id="jobmarket_daily",
    description="Collect DE and AI/ML job postings, check them, build the warehouse with dbt",
    schedule="0 7 * * *",  # 07:00 UTC, 08:00 in Germany in winter
    start_date=datetime(2026, 12, 1),
    catchup=False,  # the API only returns today's postings, so past runs cannot be backfilled
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["jobmarket"],
) as dag:

    def step(task_id: str, command: str, **kwargs) -> BashOperator:
        return BashOperator(task_id=task_id, bash_command=f"{CLI} {command}", cwd=PROJECT, append_env=True, **kwargs)

    collect = step("collect", "collect", retries=3, retry_delay=timedelta(minutes=15))
    load = step("load", "load")
    # No retries: if the data is bad, running the same check again will not fix it.
    quality_check = step("quality_check", "check", retries=0)
    dbt_build = step("dbt_build", "transform")
    publish = step("publish", "publish")
    # Writes deploy/market.duckdb for the online app. Committing and pushing it stays a manual step.
    snapshot = step("snapshot", "snapshot")
    freshness = step("source_freshness", "freshness", retries=0, trigger_rule="all_done")

    collect >> load >> quality_check >> dbt_build >> [publish, freshness]
    publish >> snapshot
