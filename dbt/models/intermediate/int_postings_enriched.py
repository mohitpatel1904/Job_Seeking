from jobmarket.enrich import enrich_postings


def model(dbt, session):
    # Parsing HTML, regex skill matching and role rules are much easier to write and test in Python.
    dbt.config(materialized="table")
    stg = dbt.ref("stg_postings").df()
    return enrich_postings(stg)
