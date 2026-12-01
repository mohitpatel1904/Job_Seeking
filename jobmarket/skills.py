"""Skill catalog and extractor.

Each skill has a name, a category and a list of regex patterns (English and German).
Patterns are matched case-insensitively with custom word boundaries, so "Spark" does not
match "Sparkasse", "SQL" does not match "MySQL" and "RAG" does not match "Auftrag".

To add a skill: append a line to CATALOG and add a test case in tests/test_skills.py.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    patterns: tuple[str, ...]


def _s(name: str, category: str, *patterns: str) -> Skill:
    return Skill(name, category, patterns or (re.escape(name.lower()),))


CATALOG: list[Skill] = [
    # languages
    _s("Python", "Languages"),
    _s("SQL", "Languages", r"sql", r"t-sql", r"pl/sql"),
    _s("Scala", "Languages"),
    _s("Java", "Languages", r"java(?!\s*script)"),
    _s("Go", "Languages", r"golang", r"go\s+\(golang\)"),
    _s("Rust", "Languages"),
    _s("C++", "Languages", r"c\+\+"),
    # processing and orchestration
    _s("Spark", "Processing", r"spark", r"pyspark", r"apache\s+spark", r"spark\s+sql"),
    _s("pandas", "Processing"),
    _s("Polars", "Processing"),
    _s("dbt", "Processing", r"dbt"),
    _s("Flink", "Processing", r"flink"),
    _s("Hadoop", "Processing", r"hadoop", r"hdfs", r"hive"),
    _s("Kafka", "Streaming", r"kafka"),
    _s("Kinesis", "Streaming", r"kinesis"),
    _s("Pub/Sub", "Streaming", r"pub/sub", r"pubsub"),
    _s("Airflow", "Orchestration", r"airflow"),
    _s("Dagster", "Orchestration"),
    _s("Prefect", "Orchestration"),
    # storage and warehouses
    _s("Databricks", "Warehouse / lake"),
    _s("Snowflake", "Warehouse / lake"),
    _s("BigQuery", "Warehouse / lake", r"big\s?query"),
    _s("Redshift", "Warehouse / lake"),
    _s("Synapse", "Warehouse / lake", r"azure\s+synapse", r"synapse\s+analytics"),
    _s("DuckDB", "Warehouse / lake"),
    _s("Data lake / lakehouse", "Warehouse / lake", r"data\s*lakes?", r"lakehouse", r"delta\s+lake", r"apache\s+iceberg", r"iceberg"),
    _s("Data warehouse", "Warehouse / lake", r"data\s*warehous\w*", r"dwh", r"datawarehouse\w*"),
    _s("PostgreSQL", "Databases", r"postgres", r"postgresql"),
    _s("MySQL", "Databases"),
    _s("MongoDB", "Databases", r"mongo\s?db", r"mongo"),
    _s("Elasticsearch", "Databases", r"elastic\s?search", r"opensearch"),
    _s("Redis", "Databases"),
    _s("Vector databases", "LLM / GenAI", r"vector\s*(databases?|db|stores?|search)", r"vektordatenbank\w*",
       r"pinecone", r"weaviate", r"qdrant", r"milvus", r"chroma\s?db", r"pgvector", r"faiss"),
    # data engineering concepts
    _s("ETL / ELT", "DE concepts", r"etl", r"elt", r"etl/elt", r"elt/etl", r"data\s+pipelines?", r"datenpipelines?", r"daten-pipelines?"),
    _s("Data modelling", "DE concepts", r"data\s*model+ing", r"datenmodell\w*", r"dimensional\s+model\w*", r"star\s+schema", r"data\s+vault"),
    _s("Data quality", "DE concepts", r"data\s+quality", r"datenqualität", r"great\s+expectations", r"data\s+observability"),
    _s("Data governance", "DE concepts", r"data\s+governance", r"daten-?governance", r"data\s+catalog\w*", r"data\s+lineage"),
    # cloud and devops
    _s("AWS", "Cloud", r"aws", r"amazon\s+web\s+services"),
    _s("Azure", "Cloud", r"azure", r"microsoft\s+fabric"),
    _s("GCP", "Cloud", r"gcp", r"google\s+cloud"),
    _s("Docker", "DevOps", r"docker", r"container\w*"),
    _s("Kubernetes", "DevOps", r"kubernetes", r"k8s", r"aks", r"eks", r"gke"),
    _s("Terraform", "DevOps", r"terraform", r"infrastructure\s+as\s+code", r"iac"),
    _s("CI/CD", "DevOps", r"ci/cd", r"cicd", r"github\s+actions", r"gitlab\s+ci", r"jenkins", r"azure\s+devops"),
    _s("Git", "DevOps", r"git"),
    _s("Linux", "DevOps"),
    # ML
    _s("Machine learning", "ML", r"machine\s+learning", r"maschinelle[mns]?\s+lernen", r"ml"),
    _s("Deep learning", "ML", r"deep\s+learning", r"neural\s+networks?", r"neuronale\w*\s+netz\w*"),
    _s("PyTorch", "ML", r"py\s?torch"),
    _s("TensorFlow", "ML", r"tensorflow", r"keras"),
    _s("scikit-learn", "ML", r"scikit-?learn", r"sklearn"),
    _s("Hugging Face", "ML", r"hugging\s?face"),
    _s("NLP", "ML", r"nlp", r"natural\s+language\s+processing"),
    _s("Computer vision", "ML", r"computer\s+vision", r"bildverarbeitung"),
    _s("Statistics", "ML", r"statisti\w*"),
    _s("MLOps", "MLOps", r"mlops", r"ml\s?ops"),
    _s("MLflow", "MLOps"),
    _s("Kubeflow", "MLOps"),
    _s("SageMaker", "MLOps", r"sage\s?maker"),
    _s("Vertex AI", "MLOps", r"vertex\s+ai"),
    _s("Model serving", "MLOps", r"model\s+serving", r"model\s+deployment", r"inference\s+(server|optimi\w*)", r"vllm", r"triton", r"onnx"),
    # LLM / GenAI
    _s("LLMs", "LLM / GenAI", r"llms?", r"large\s+language\s+models?", r"gpt-?[45o]\w*", r"gen\s?ai", r"generative\s+(ai|ki)", r"sprachmodell\w*"),
    _s("RAG", "LLM / GenAI", r"rag", r"retrieval[\s-]+augmented"),
    _s("LangChain", "LLM / GenAI", r"lang\s?chain", r"lang\s?graph"),
    _s("LlamaIndex", "LLM / GenAI", r"llama\s?index"),
    _s("Embeddings", "LLM / GenAI", r"embeddings?", r"semantic\s+search"),
    _s("Fine-tuning", "LLM / GenAI", r"fine-?tuning", r"lora", r"rlhf"),
    _s("Prompt engineering", "LLM / GenAI", r"prompt\s+engineering", r"prompting"),
    _s("AI agents", "LLM / GenAI", r"agentic", r"ai\s+agents?", r"ki-agenten", r"multi-?agent\w*", r"mcp"),
    _s("LLM evaluation", "LLM / GenAI", r"llm\s+eval\w*", r"evals", r"model\s+evaluation", r"ragas"),
    # APIs and BI
    _s("FastAPI", "APIs"),
    _s("Flask", "APIs"),
    _s("REST APIs", "APIs", r"rest(ful)?(\s+|-)?apis?", r"rest\s+services?"),
    _s("Power BI", "BI", r"power\s?bi"),
    _s("Tableau", "BI"),
    _s("Looker", "BI"),
]

SKILLS_BY_NAME = {s.name: s for s in CATALOG}

# Not preceded or followed by something that would make it part of a longer word.
_BOUNDARY_L = r"(?<![\w+#/.-])"
_BOUNDARY_R = r"(?![\w+#-])"

_COMPILED = [
    (s, re.compile(_BOUNDARY_L + "(?:" + "|".join(s.patterns) + ")" + _BOUNDARY_R, re.I))
    for s in CATALOG
]


def extract_skills(text: str) -> list[Skill]:
    return [s for s, rx in _COMPILED if rx.search(text)]


_GERMAN_REQUIRED = re.compile(
    r"deutschkenntnisse|deutsch\w*\s+(in\s+wort\s+und\s+schrift|fließend|fliessend|verhandlungssicher|auf\s+c1|\(?c1|\(?c2|\(?b2)|"
    r"(fließende\w*|fliessende\w*|verhandlungssichere\w*|sehr\s+gute\w*|gute\w*|exzellente\w*)\s+deutsch|"
    r"(fluent|native|business[\s-]+(level|fluent)|excellent|very\s+good|good|strong|proficient)\s+(command\s+of\s+|level\s+of\s+|knowledge\s+of\s+)?german|"
    r"german\s*\(?(c1|c2|b2|fluent|native)|german\s+(language\s+)?(skills|proficiency)|german[\s-]+speaking|"
    r"german\s+is\s+(a\s+)?(must|required)",
    re.I,
)

_GERMAN_NICE = re.compile(r"german\s+is\s+a\s+plus|german\s+(would\s+be|is)\s+(nice|beneficial|an\s+advantage)|deutsch\w*\s+(von\s+vorteil|wünschenswert)", re.I)


def german_requirement(text: str, language: str) -> str:
    """'required', 'nice to have' or 'not mentioned'. A posting written in German counts as required."""
    if _GERMAN_NICE.search(text):
        return "nice to have"
    if _GERMAN_REQUIRED.search(text) or language == "de":
        return "required"
    return "not mentioned"
