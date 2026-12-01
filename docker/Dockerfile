FROM apache/airflow:3.1.0-python3.12

# The pipeline and dbt get their own virtualenv so their packages never conflict with Airflow's.
USER root
RUN python -m venv /opt/jobvenv && chown -R airflow: /opt/jobvenv
USER airflow

COPY requirements.txt /tmp/requirements.txt
RUN /opt/jobvenv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
