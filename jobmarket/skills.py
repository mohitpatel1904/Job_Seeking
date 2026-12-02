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

    # ---- added in phase 2 so that non-data fields get real skill lists ----
    # more languages
    _s("JavaScript", "Languages", r"javascript", r"ecmascript", r"es6", r"js"),
    _s("TypeScript", "Languages", r"typescript"),
    _s("C#", "Languages", r"c#", r"c\s+sharp"),
    _s("C", "Languages", r"embedded\s+c", r"c/c\+\+", r"ansi\s+c", r"programmiersprache\s+c",
       r"programming\s+in\s+c", r"(?-i:C)(?=\s*(?:,|/|und|and|or|oder)\s*(?:c\+\+|python|java|rust|assembler|assembly))"),
    _s("PHP", "Languages", r"php"),
    _s("Ruby", "Languages", r"ruby", r"ruby\s+on\s+rails"),
    _s("Kotlin", "Languages", r"kotlin"),
    _s("Swift", "Languages", r"swiftui", r"(?-i:Swift)(?!\s+(?:payments?|messages?|messaging|network|transfers?|codes?))"),
    _s("R", "Languages", r"r\s+programming", r"rstudio", r"tidyverse", r"(?-i:R)(?=\s*(?:,|/|und|and|or|oder)\s*(?:python|sql|sas|stata|matlab))",
       r"(?:python|sql|sas|stata|matlab)\s*(?:,|/|und|and|or|oder)\s*(?-i:R)"),
    _s("Bash / shell", "Languages", r"bash", r"shell[\s-]?script\w*", r"shell\s+scripting", r"zsh"),
    _s("PowerShell", "Languages", r"powershell"),
    _s("MATLAB / Simulink", "Languages", r"matlab", r"simulink"),

    # frontend
    _s("React", "Frontend", r"react(?:\.?js)?(?!\s+(?:to|quickly|fast|swiftly|accordingly|appropriately|on|in\s+time))"),
    _s("Next.js", "Frontend", r"next\.?js"),
    _s("Angular", "Frontend", r"angular(?:js)?"),
    _s("Vue", "Frontend", r"vue(?:\.?js)?", r"nuxt(?:\.?js)?"),
    _s("Svelte", "Frontend", r"svelte(?:kit)?"),
    _s("HTML / CSS", "Frontend", r"html5?", r"css3?", r"scss", r"sass", r"tailwind(?:\s*css)?"),
    _s("Redux / state management", "Frontend", r"redux", r"zustand", r"mobx", r"ngrx", r"pinia", r"state\s+management"),
    _s("Frontend build tools", "Frontend", r"webpack", r"vite(?:js|\.js)", r"vite\s*(?:,|/|und|and|or|oder)\s*(?:webpack|esbuild|rollup)", r"(?:webpack|esbuild|rollup)\s*(?:,|/|und|and|or|oder)\s*vite", r"esbuild", r"rollup"),
    _s("Accessibility", "Frontend", r"(?:web|digital)\s+accessibility", r"accessibility\s+(?:standards|guidelines|requirements|testing|best\s+practices)", r"barrierefrei\w*", r"wcag", r"bitv", r"a11y"),

    # backend
    _s("Node.js", "Backend", r"node\.?js", r"nest\.?js", r"express\.?js", r"deno", r"bun"),
    _s("Spring", "Backend", r"spring[\s-]*boot", r"spring\s+(?:framework|cloud|security|data|batch|webflux|mvc)",
       r"java\s*(?:,|/|&|und|and)\s*spring"),
    _s(".NET", "Backend", r"\.net(?:\s+core|\s+framework)?", r"asp\.net(?:\s+core)?", r"dotnet", r"entity\s+framework"),
    _s("Django", "Backend", r"django"),
    _s("Laravel / Symfony", "Backend", r"laravel", r"symfony"),
    _s("GraphQL", "Backend", r"graphql"),
    _s("gRPC", "Backend", r"grpc", r"protobuf", r"protocol\s+buffers"),
    _s("Microservices", "Architecture", r"micro-?services?", r"microservice-?architektur\w*"),
    _s("Distributed systems", "Architecture", r"distributed\s+systems?", r"verteilte\w*\s+system\w*"),
    _s("Software architecture", "Architecture", r"software[\s-]?architektur\w*", r"software\s+architecture", r"system\s+design",
       r"clean\s+architecture", r"domain[\s-]driven(?:\s+design)?", r"ddd", r"hexagonal\s+architecture"),
    _s("Messaging", "Architecture", r"rabbitmq", r"activemq", r"sqs", r"nats", r"message\s+(?:queues?|brokers?)", r"event[\s-]driven"),
    _s("Object-oriented programming", "Architecture", r"object[\s-]oriented", r"objektorientiert\w*", r"oop", r"design\s+patterns"),
    _s("Serverless", "Cloud", r"serverless", r"aws\s+lambda", r"lambda\s+functions?", r"azure\s+functions", r"cloud\s+functions"),
    _s("SQL Server", "Databases", r"sql\s*server", r"mssql", r"ms\s*sql"),
    _s("Oracle", "Databases", r"oracle"),
    _s("NoSQL", "Databases", r"nosql", r"dynamodb", r"cassandra", r"couchbase", r"firestore"),

    # mobile
    _s("iOS", "Mobile", r"ios", r"xcode"),
    _s("Android", "Mobile", r"android", r"jetpack\s+compose"),
    _s("Flutter", "Mobile", r"flutter", r"dart"),
    _s("React Native", "Mobile", r"react\s+native"),

    # devops and observability
    _s("Ansible", "DevOps", r"ansible"),
    _s("Helm", "DevOps", r"helm\s*charts?", r"kubernetes\s*(?:,|/|und|and|&)\s*helm", r"helm\s*(?:,|/|und|and|&)\s*(?:kubernetes|argo\w*)"),
    _s("GitOps / Argo CD", "DevOps", r"gitops", r"argo\s?cd", r"flux\s?cd"),
    _s("OpenShift", "DevOps", r"openshift"),
    _s("Nginx", "DevOps", r"nginx", r"apache\s+httpd", r"haproxy", r"traefik"),
    _s("Prometheus / Grafana", "Observability", r"prometheus", r"grafana", r"loki"),
    _s("ELK / OpenTelemetry", "Observability", r"elk(?:\s+stack)?", r"kibana", r"logstash", r"opentelemetry", r"otel", r"jaeger"),
    _s("Datadog / New Relic", "Observability", r"datadog", r"new\s+relic", r"dynatrace", r"splunk\s+observability"),
    _s("Observability", "Observability", r"observability", r"sre", r"site\s+reliability"),

    # IT systems and networking
    _s("Active Directory / Entra ID", "IT systems", r"active\s+directory", r"entra(?:\s+id)?", r"azure\s+ad", r"ldap", r"gpo", r"group\s+polic(?:y|ies)", r"gruppenrichtlinien"),
    _s("Microsoft 365", "IT systems", r"microsoft\s+365", r"m365", r"office\s*365", r"o365", r"exchange\s+(?:online|server)", r"ms\s+exchange", r"sharepoint"),
    _s("Intune / endpoint management", "IT systems", r"intune", r"sccm", r"mecm", r"endpoint\s+management", r"jamf", r"baramundi", r"mobile\s+device\s+management"),
    _s("Windows", "IT systems", r"windows\s*server", r"windows\s*1[01]", r"(?-i:Windows)"),
    _s("Virtualization", "IT systems", r"vmware", r"vsphere", r"esxi", r"hyper-?v", r"proxmox", r"virtualisierung\w*", r"virtuali[sz]ation"),
    _s("Citrix / VDI", "IT systems", r"citrix", r"vdi", r"avd", r"azure\s+virtual\s+desktop"),
    _s("ITIL / IT service management", "IT systems", r"itil", r"itsm", r"servicenow", r"jira\s+service\s+management", r"otrs", r"topdesk",
       r"ticketsystem\w*", r"ticket-?system\w*"),
    _s("Backup / recovery", "IT systems", r"backup[\s-]?(?:systems?|l(?:ö|oe)sungen|strateg\w*|konzept\w*|software|management|infrastru\w*)", r"backup\s*(?:and|&|und|/)\s*recovery", r"veeam", r"disaster\s+recovery", r"datensicherung\w*"),
    _s("IT support", "IT systems", r"1st[\s-]level", r"2nd[\s-]level", r"3rd[\s-]level", r"first[\s-]level", r"second[\s-]level",
       r"service\s?desk", r"help\s?desk", r"it-?support", r"anwenderbetreuung", r"benutzerbetreuung", r"client-?management"),
    _s("Networking", "Networking", r"tcp/ip", r"dhcp", r"dns", r"vpn", r"vlan\w*", r"lan/wan", r"wan", r"sd-wan", r"bgp", r"ospf",
       r"routing\s*(?:und|and|&|/)\s*switching", r"cisco", r"juniper", r"netzwerktechnik", r"netzwerkadministration",
       r"netzwerkinfrastruktur", r"network\s+(?:engineering|administration|infrastructure|protocols)", r"wlan"),
    _s("Fachinformatiker", "IT systems", r"fachinformatiker\w*", r"systemintegration"),

    # SAP and ERP
    _s("SAP", "SAP / ERP", r"sap"),
    _s("SAP S/4HANA", "SAP / ERP", r"s/4\s?hana", r"s4\s?hana", r"sap\s+hana", r"hana"),
    _s("ABAP", "SAP / ERP", r"abap(?:\s+oo)?", r"abap\s+rap", r"cds\s+views?"),
    _s("SAP FI/CO", "SAP / ERP", r"fi/?co", r"sap\s+fi", r"sap\s+co", r"sap\s+finance"),
    _s("SAP MM/SD", "SAP / ERP", r"sap\s+(?:mm|sd|pp|wm|ewm|le|qm|pm)", r"mm/sd", r"sd/mm"),
    _s("SAP BTP", "SAP / ERP", r"btp", r"business\s+technology\s+platform", r"sap\s+cloud\s+platform"),
    _s("SAP Fiori / UI5", "SAP / ERP", r"fiori", r"sapui5", r"ui5"),
    _s("ERP", "SAP / ERP", r"erp(?:-system\w*)?", r"enterprise\s+resource\s+planning"),
    _s("Microsoft Dynamics", "SAP / ERP", r"dynamics\s*365", r"navision", r"business\s+central", r"dynamics\s+(?:ax|nav|crm)"),
    _s("Salesforce", "SAP / ERP", r"salesforce", r"apex\s+(?:code|classes|triggers)"),

    # security
    _s("SIEM", "Security", r"siem", r"splunk", r"microsoft\s+sentinel", r"azure\s+sentinel", r"qradar", r"elastic\s+security"),
    _s("SOC", "Security", r"soc(?!\s*2)", r"security\s+operations\s+cent(?:er|re)"),
    _s("Incident response", "Security", r"incident\s+response", r"incident\s+handling", r"forensi\w*", r"dfir", r"csirt"),
    _s("Penetration testing", "Security", r"penetration\s+test\w*", r"pentest\w*", r"red\s+team\w*", r"ethical\s+hacking", r"offensive\s+security"),
    _s("Identity and access management", "Security", r"identity\s+(?:and|&)\s+access", r"iam", r"identity\s+management", r"access\s+management",
       r"okta", r"keycloak", r"single\s+sign-?on", r"sso", r"privileged\s+access"),
    _s("ISO 27001 / ISMS", "Security", r"iso\s*/?\s*(?:iec\s*)?27001", r"isms", r"iso\s*27002"),
    _s("Security compliance", "Security", r"nis-?2", r"dora", r"bsi[\s-]+(?:it-)?grundschutz", r"it-grundschutz", r"soc\s*2", r"tisax",
       r"iec\s*62443", r"kritis", r"pci[\s-]dss"),
    _s("GDPR", "Security", r"gdpr", r"dsgvo"),
    _s("Vulnerability management", "Security", r"vulnerability\s+(?:management|scanning|assessments?)", r"schwachstellen\w*", r"cve", r"qualys", r"tenable", r"nessus"),
    _s("Threat detection", "Security", r"threat\s+(?:detection|intelligence|hunting|model\w*)", r"mitre\s+att&ck", r"bedrohungs\w*"),
    _s("EDR / XDR", "Security", r"edr", r"xdr", r"crowdstrike", r"sentinelone", r"microsoft\s+defender", r"defender\s+for\s+endpoint"),
    _s("Firewalls", "Security", r"firewall\w*", r"palo\s+alto", r"fortinet", r"fortigate", r"check\s?point", r"sophos", r"waf"),
    _s("Cloud security", "Security", r"cloud\s+security", r"cspm", r"cnapp", r"wiz"),
    _s("Cryptography / PKI", "Security", r"cryptograph\w*", r"kryptograph\w*", r"pki", r"hsm", r"zertifikatsmanagement", r"certificate\s+management"),
    _s("Application security", "Security", r"appsec", r"application\s+security", r"owasp", r"sast", r"dast", r"secure\s+coding", r"devsecops"),

    # testing
    _s("Test automation", "Testing", r"test\s*automati\w*", r"testautomatisierung\w*", r"automated\s+test\w*", r"automati\w*\s+tests?"),
    _s("Playwright", "Testing", r"playwright"),
    _s("Selenium", "Testing", r"selenium", r"webdriver"),
    _s("Cypress", "Testing", r"cypress"),
    _s("Appium", "Testing", r"appium", r"espresso", r"xcuitest"),
    _s("Unit testing / TDD", "Testing", r"unit[\s-]?tests?", r"unit[\s-]testing", r"tdd", r"test[\s-]driven", r"junit", r"pytest", r"jest", r"vitest",
       r"mocha", r"testng", r"xunit", r"nunit"),
    _s("Manual testing", "Testing", r"manual\s+test\w*", r"manuelle\w*\s+test\w*", r"test\s?cases?", r"testf(?:ä|ae)ll\w*", r"testfall\w*",
       r"test\s?plans?", r"testkonzept\w*", r"teststrateg\w*", r"test\s+strateg\w*"),
    _s("ISTQB", "Testing", r"istqb"),
    _s("Performance testing", "Testing", r"performance\s+test\w*", r"load\s+test\w*", r"last-?test\w*", r"jmeter", r"k6", r"gatling", r"locust"),
    _s("API testing", "Testing", r"api\s+test\w*", r"postman", r"rest[\s-]?assured", r"soapui"),
    _s("BDD", "Testing", r"bdd", r"cucumber", r"gherkin", r"behavio(?:u)?r[\s-]driven"),

    # embedded, hardware, automation
    _s("Embedded systems", "Embedded", r"embedded\s+(?:systems?|software|linux|development|entwicklung|c|c\+\+|devices?|engineer\w*|hardware|programming)", r"eingebettete\w*", r"firmware"),
    _s("Microcontrollers", "Embedded", r"micro-?controller\w*", r"mikrocontroller\w*", r"stm32", r"arm\s+cortex", r"esp32", r"arduino", r"raspberry\s+pi"),
    _s("RTOS", "Embedded", r"rtos", r"freertos", r"zephyr", r"real-?time\s+operating\s+systems?", r"echtzeitbetriebssystem\w*"),
    _s("PLC / Siemens TIA", "Embedded", r"plc", r"sps", r"speicherprogrammierbare\w*", r"tia[\s-]portal", r"step\s*7", r"codesys", r"twincat",
       r"beckhoff", r"simatic", r"wincc", r"iec\s*61131"),
    _s("Industrial communication", "Embedded", r"profinet", r"profibus", r"ethercat", r"modbus", r"opc[\s-]?ua", r"can[\s-]?bus", r"can\s+fd",
       r"canopen", r"j1939", r"lin[\s-]bus", r"automotive\s+ethernet", r"mqtt"),
    _s("AUTOSAR", "Embedded", r"autosar"),
    _s("Functional safety", "Embedded", r"iso\s*26262", r"functional\s+safety", r"funktionale\s+sicherheit", r"iec\s*61508", r"aspice",
       r"automotive\s+spice", r"sil\s*[1-4]"),
    _s("ROS", "Embedded", r"ros\s*2?", r"robot\s+operating\s+system"),
    _s("Robotics", "Embedded", r"robotics", r"robotik", r"robot\s+arms?", r"motion\s+planning", r"slam"),
    _s("Control engineering", "Embedded", r"regelungstechnik", r"control\s+(?:engineering|systems|theory|loops?)", r"motion\s+control",
       r"antriebstechnik", r"pid"),
    _s("Sensors / sensor fusion", "Embedded", r"sensor\s*fusion", r"sensorik", r"lidar", r"kalman", r"imu", r"radar\s+sensors?"),
    _s("Electrical engineering", "Embedded", r"elektrotechnik", r"electrical\s+engineering", r"elektronik", r"electronics", r"eplan",
       r"schaltpl(?:ä|ae)n\w*", r"schematics?"),
    _s("FPGA", "Embedded", r"fpga", r"vhdl", r"verilog", r"systemverilog"),
    _s("PCB design", "Embedded", r"pcb", r"leiterplatt\w*", r"altium", r"kicad"),
    _s("Simulation", "Embedded", r"gazebo", r"isaac\s+sim", r"mujoco", r"hardware-in-the-loop", r"hil", r"sil\s+test\w*"),

    # design
    _s("Figma", "Design", r"figma"),
    _s("User research", "Design", r"user\s+research", r"ux\s+research", r"nutzerforschung", r"user\s+interviews?", r"nutzerinterviews?",
       r"customer\s+interviews?", r"personas?"),
    _s("Prototyping", "Design", r"prototyping", r"prototypen", r"click-?dummies", r"clickable\s+prototypes?", r"interactive\s+prototypes?"),
    _s("Usability testing", "Design", r"usability(?:[\s-]?tests?|[\s-]testing)?", r"user\s+testing", r"nutzertests?"),
    _s("Design systems", "Design", r"design\s?systems?", r"designsystem\w*", r"component\s+librar\w*", r"style\s?guides?"),
    _s("Interaction design", "Design", r"interaction\s+design", r"interaktionsdesign", r"user\s+flows?", r"wireframe\w*", r"information\s+architecture",
       r"ux/ui", r"ui/ux", r"ux\s+design", r"ui\s+design"),
    _s("Adobe Creative Cloud", "Design", r"adobe\s+(?:xd|creative\s+(?:cloud|suite)|illustrator|photoshop|indesign|after\s+effects)",
       r"photoshop", r"illustrator", r"indesign"),

    # analytics
    _s("Excel", "Analytics", r"(?-i:Excel)(?!\s+(?:at|in)\b)", r"ms\s+excel", r"microsoft\s+excel", r"excel-?kenntnisse", r"vba", r"power\s+query"),
    _s("Reporting / dashboards", "Analytics", r"dashboards?", r"berichtswesen", r"(?:management|financial|ad[\s-]hoc|kpi)[\s-]+reporting",
       r"reporting[\s-]+(?:tools?|dashboards?|systems?|solutions?)", r"kpi[\s-]?(?:dashboards?|tracking)"),
    _s("Web analytics", "Analytics", r"google\s+analytics", r"ga4", r"matomo", r"adobe\s+analytics", r"google\s+tag\s+manager", r"mixpanel", r"amplitude"),
    _s("A/B testing", "Analytics", r"a/b[\s-]?test\w*", r"experimentation", r"split\s+test\w*"),
    _s("Qlik", "BI", r"qlik(?:\s*sense|view)?"),
    _s("SAS / SPSS", "Analytics", r"sas", r"spss", r"stata"),

    # ways of working
    _s("Agile / Scrum", "Ways of working", r"scrum", r"kanban", r"safe\s+framework",
       r"agile\s+(?:methods?|methodolog\w*|practices|development|software\s+development|environment|teams?|frameworks?)",
       r"agile[nmr]?\s+(?:methoden|arbeitsweise\w*|projektmanagement|softwareentwicklung|umfeld|teams?)"),
    _s("Jira / Confluence", "Ways of working", r"jira", r"confluence"),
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
