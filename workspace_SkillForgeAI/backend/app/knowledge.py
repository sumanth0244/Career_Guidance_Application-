"""SkillForge AI — role & skill knowledge base.

Every recommendation the agent makes is traceable to an entry in this file.
No hidden model weights, no black-box scoring: judges (and users) can audit it.
"""

from __future__ import annotations


def R(title: str, provider: str, url: str, hours: float, free: bool = True) -> dict:
    return {"title": title, "provider": provider, "url": url, "hours": hours, "free": free}


# ---------------------------------------------------------------------------
# Skill catalog
# stage: 1 = foundations, 2 = core craft, 3 = advanced / specialisation
# effort: approximate hours to go from "none" to "advanced"
# demand: 1-5 market signal (curated from public job-posting analyses, 2025)
# ---------------------------------------------------------------------------
SKILLS: dict[str, dict] = {
    "python": {
        "name": "Python", "category": "Programming", "stage": 1, "effort": 120, "demand": 5,
        "aliases": ["py", "python3"],
        "blurb": "General-purpose language that anchors data, ML and backend work.",
        "why": "Python is the working language of data and AI teams; it appears in most ML job posts as a hard requirement.",
        "resources": [
            R("Python for Everybody", "University of Michigan / Coursera", "https://www.coursera.org/specializations/python", 60),
            R("Learn Python the Right Way", "Open textbook", "https://learnpythontherightway.com/", 40),
        ],
    },
    "javascript": {
        "name": "JavaScript", "category": "Programming", "stage": 1, "effort": 110, "demand": 5,
        "aliases": ["js", "es6", "ecmascript"],
        "blurb": "The language of the web runtime.",
        "why": "Every frontend role screens for JavaScript fundamentals: closures, async, the event loop, modules.",
        "resources": [
            R("JavaScript.info", "javascript.info", "https://javascript.info/", 50),
            R("MDN JavaScript Guide", "Mozilla", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", 35),
        ],
    },
    "typescript": {
        "name": "TypeScript", "category": "Programming", "stage": 2, "effort": 60, "demand": 5,
        "aliases": ["ts"],
        "blurb": "Typed JavaScript for maintainable codebases.",
        "why": "Most production React codebases are TypeScript; typing is a common interview and code-review signal.",
        "resources": [
            R("TypeScript Handbook", "Microsoft", "https://www.typescriptlang.org/docs/handbook/intro.html", 25),
            R("Total TypeScript Essentials", "Total TypeScript", "https://www.totaltypescript.com/books/total-typescript-essentials", 20),
        ],
    },
    "sql": {
        "name": "SQL", "category": "Data", "stage": 1, "effort": 60, "demand": 5,
        "aliases": ["postgres", "postgresql", "mysql", "queries"],
        "blurb": "Querying relational data with joins, aggregation and window functions.",
        "why": "SQL is the single most frequently requested technical skill across data, product and backend roles.",
        "resources": [
            R("SQLBolt interactive lessons", "SQLBolt", "https://sqlbolt.com/", 12),
            R("Mode SQL Tutorial", "Mode Analytics", "https://mode.com/sql-tutorial/", 15),
        ],
    },
    "git": {
        "name": "Git & GitHub", "category": "Programming", "stage": 1, "effort": 25, "demand": 5,
        "aliases": ["github", "version control"],
        "blurb": "Branching, pull requests and collaborative version control.",
        "why": "Hiring managers use your commit history as evidence that you ship; it is also the default collaboration layer.",
        "resources": [
            R("Git Immersion", "Git Immersion", "https://gitimmersion.com/", 8),
            R("GitHub Skills", "GitHub", "https://skills.github.com/", 6),
        ],
    },
    "bash": {
        "name": "Shell & Bash", "category": "Programming", "stage": 1, "effort": 40, "demand": 4,
        "aliases": ["shell", "linux shell", "command line"],
        "blurb": "Automating routine work from the terminal.",
        "why": "Shell fluency is assumed in DevOps and expected in backend roles for debugging and automation.",
        "resources": [
            R("The Missing Semester", "MIT", "https://missing.csail.mit.edu/", 20),
            R("Bash Scripting Guide", "tldp.org", "https://tldp.org/HOWTO/Bash-Prog-Intro-HOWTO.html", 10),
        ],
    },
    "java": {
        "name": "Java", "category": "Programming", "stage": 1, "effort": 140, "demand": 4,
        "aliases": ["jvm", "spring"],
        "blurb": "Strongly-typed language common in large backend systems.",
        "why": "Enterprise and fintech backend roles frequently require Java and the Spring ecosystem.",
        "resources": [
            R("Java Tutorial", "Oracle", "https://dev.java/learn/", 45),
            R("Spring Boot Guides", "Spring", "https://spring.io/guides", 25),
        ],
    },
    "go": {
        "name": "Go", "category": "Programming", "stage": 2, "effort": 80, "demand": 4,
        "aliases": ["golang"],
        "blurb": "Simple, fast language for services and infrastructure.",
        "why": "Cloud-native and platform teams increasingly use Go for high-throughput services.",
        "resources": [
            R("A Tour of Go", "Google", "https://go.dev/tour/", 15),
            R("Go by Example", "Go by Example", "https://gobyexample.com/", 12),
        ],
    },
    "r": {
        "name": "R", "category": "Programming", "stage": 2, "effort": 70, "demand": 2,
        "aliases": ["rstats"],
        "blurb": "Statistical computing and analysis.",
        "why": "Still common in research, biotech and analytics teams that lean on statistical packages.",
        "resources": [R("R for Data Science", "Hadley Wickham", "https://r4ds.hadley.nz/", 30)],
    },
    "html-css": {
        "name": "HTML & CSS", "category": "Frontend", "stage": 1, "effort": 70, "demand": 5,
        "aliases": ["html", "css", "responsive design"],
        "blurb": "Semantic markup, layout, responsive design and the box model.",
        "why": "Layout and accessibility fundamentals show up in every frontend interview and take-home task.",
        "resources": [
            R("Responsive Web Design", "freeCodeCamp", "https://www.freecodecamp.org/learn/2022/responsive-web-design/", 40),
            R("Learn CSS", "web.dev", "https://web.dev/learn/css", 20),
        ],
    },
    "react": {
        "name": "React", "category": "Frontend", "stage": 2, "effort": 100, "demand": 5,
        "aliases": ["reactjs", "react.js", "hooks"],
        "blurb": "Component model, hooks, state and rendering behaviour.",
        "why": "React remains the most requested frontend framework in job postings by a wide margin.",
        "resources": [
            R("React Learn", "React team", "https://react.dev/learn", 30),
            R("Epic React (free intro)", "Kent C. Dodds", "https://epicreact.dev/", 15),
        ],
    },
    "nextjs": {
        "name": "Next.js", "category": "Frontend", "stage": 3, "effort": 60, "demand": 4,
        "aliases": ["next"],
        "blurb": "Server rendering, routing and full-stack React.",
        "why": "Production React teams often use Next.js for routing, SEO and server-side data fetching.",
        "resources": [R("Next.js Learn", "Vercel", "https://nextjs.org/learn", 25)],
    },
    "state-management": {
        "name": "State Management", "category": "Frontend", "stage": 2, "effort": 40, "demand": 4,
        "aliases": ["redux", "zustand", "react query", "data fetching"],
        "blurb": "Choosing where state lives and keeping it predictable.",
        "why": "Interviewers probe how you separate server state, UI state and derived state in real apps.",
        "resources": [
            R("Managing State", "React docs", "https://react.dev/learn/managing-state", 10),
            R("Thinking in React Query", "TkDodo", "https://tkdodo.eu/blog/thinking-in-react-query", 6),
        ],
    },
    "testing-frontend": {
        "name": "Frontend Testing", "category": "Frontend", "stage": 2, "effort": 45, "demand": 4,
        "aliases": ["jest", "vitest", "react testing library", "playwright"],
        "blurb": "Unit, component and end-to-end tests that catch real regressions.",
        "why": "Teams hiring mid-level engineers expect tests to be part of your definition of done.",
        "resources": [
            R("Testing Library docs", "Testing Library", "https://testing-library.com/docs/", 12),
            R("Playwright docs", "Microsoft", "https://playwright.dev/docs/intro", 10),
        ],
    },
    "accessibility": {
        "name": "Web Accessibility", "category": "Frontend", "stage": 3, "effort": 35, "demand": 3,
        "aliases": ["a11y", "wcag", "aria"],
        "blurb": "Building interfaces usable with keyboards and assistive tech.",
        "why": "Accessibility is increasingly a legal and procurement requirement, and a strong differentiator in portfolios.",
        "resources": [
            R("Learn Accessibility", "web.dev", "https://web.dev/learn/accessibility", 15),
            R("WCAG Quick Reference", "W3C", "https://www.w3.org/WAI/WCAG22/quickref/", 5),
        ],
    },
    "performance-web": {
        "name": "Web Performance", "category": "Frontend", "stage": 3, "effort": 40, "demand": 3,
        "aliases": ["core web vitals", "lighthouse"],
        "blurb": "Measuring and improving load and interaction speed.",
        "why": "Performance work is a visible, measurable way to demonstrate senior-level impact.",
        "resources": [R("Learn Performance", "web.dev", "https://web.dev/learn/performance", 15)],
    },
    "nodejs": {
        "name": "Node.js", "category": "Backend", "stage": 2, "effort": 70, "demand": 5,
        "aliases": ["node", "express", "nestjs"],
        "blurb": "Server-side JavaScript, APIs and the event loop.",
        "why": "Node powers a large share of production APIs and pairs naturally with React teams.",
        "resources": [
            R("Node.js Learn", "Node.js", "https://nodejs.org/en/learn", 25),
            R("Express Guide", "Express", "https://expressjs.com/en/guide/routing.html", 8),
        ],
    },
    "fastapi": {
        "name": "FastAPI", "category": "Backend", "stage": 2, "effort": 40, "demand": 4,
        "aliases": ["flask", "django", "python api"],
        "blurb": "Typed Python APIs with validation and automatic docs.",
        "why": "FastAPI is the default choice for serving ML models and LLM features in Python.",
        "resources": [R("FastAPI Tutorial", "FastAPI", "https://fastapi.tiangolo.com/tutorial/", 15)],
    },
    "rest-api": {
        "name": "API Design", "category": "Backend", "stage": 2, "effort": 50, "demand": 5,
        "aliases": ["rest", "http api", "openapi", "swagger"],
        "blurb": "Resources, status codes, versioning, validation and idempotency.",
        "why": "API design questions are a standard mid-level backend interview loop.",
        "resources": [
            R("API Design Guide", "Google", "https://cloud.google.com/apis/design", 10),
            R("HTTP docs", "MDN", "https://developer.mozilla.org/en-US/docs/Web/HTTP", 8),
        ],
    },
    "databases": {
        "name": "Database Design", "category": "Backend", "stage": 2, "effort": 70, "demand": 5,
        "aliases": ["database", "schema design", "indexing", "orm"],
        "blurb": "Schema modelling, indexes, transactions and query plans.",
        "why": "Most production incidents trace back to data modelling; interviewers test it directly.",
        "resources": [
            R("Use The Index, Luke", "Markus Winand", "https://use-the-index-luke.com/", 15),
            R("PostgreSQL Tutorial", "PostgreSQL", "https://www.postgresqltutorial.com/", 12),
        ],
    },
    "system-design": {
        "name": "System Design", "category": "Backend", "stage": 3, "effort": 80, "demand": 5,
        "aliases": ["architecture", "scalability", "distributed systems"],
        "blurb": "Decomposing products into services, storage and trade-offs.",
        "why": "System design is the gate to senior-level offers and increasingly appears at mid-level too.",
        "resources": [
            R("System Design Primer", "GitHub", "https://github.com/donnemartin/system-design-primer", 30),
            R("ByteByteGo newsletter", "ByteByteGo", "https://blog.bytebytego.com/", 10),
        ],
    },
    "caching": {
        "name": "Caching & Queues", "category": "Backend", "stage": 3, "effort": 35, "demand": 3,
        "aliases": ["redis", "message queue", "kafka", "async jobs"],
        "blurb": "Redis, background jobs and event-driven decoupling.",
        "why": "Async processing and caching are the first tools teams reach for when scaling.",
        "resources": [R("Redis University", "Redis", "https://university.redis.io/", 12)],
    },
    "testing-backend": {
        "name": "Backend Testing", "category": "Backend", "stage": 2, "effort": 35, "demand": 4,
        "aliases": ["pytest", "integration testing", "unit testing"],
        "blurb": "Unit and integration tests around services and data layers.",
        "why": "Reliable services are tested services; this is a routine code-review expectation.",
        "resources": [R("pytest docs", "pytest", "https://docs.pytest.org/en/stable/", 8)],
    },
    "pandas": {
        "name": "pandas & NumPy", "category": "Data", "stage": 2, "effort": 60, "demand": 5,
        "aliases": ["numpy", "dataframes"],
        "blurb": "Tabular data wrangling and vectorised computation.",
        "why": "Data manipulation is the daily craft of analyst and data-science roles.",
        "resources": [
            R("pandas 10 minutes", "pandas", "https://pandas.pydata.org/docs/user_guide/10min.html", 5),
            R("Kaggle Pandas", "Kaggle", "https://www.kaggle.com/learn/pandas", 8),
        ],
    },
    "statistics": {
        "name": "Statistics & Probability", "category": "Data", "stage": 1, "effort": 80, "demand": 4,
        "aliases": ["stats", "hypothesis testing", "probability"],
        "blurb": "Distributions, inference, confidence intervals and A/B testing.",
        "why": "Without statistics, dashboards and models produce confident nonsense; interviews test this.",
        "resources": [
            R("Statistics & Probability", "Khan Academy", "https://www.khanacademy.org/math/statistics-probability", 30),
            R("Think Stats", "Allen B. Downey", "https://greenteapress.com/wp/think-stats-2e/", 20),
        ],
    },
    "data-viz": {
        "name": "Data Visualisation", "category": "Data", "stage": 2, "effort": 40, "demand": 4,
        "aliases": ["matplotlib", "tableau", "power bi", "charts", "dashboards"],
        "blurb": "Turning analysis into clear, decision-ready visuals.",
        "why": "Stakeholders act on charts, not notebooks; visual communication is a core analyst skill.",
        "resources": [
            R("Data Visualization", "Kaggle", "https://www.kaggle.com/learn/data-visualization", 8),
            R("Storytelling with Data blog", "Cole Nussbaumer Knaflic", "https://www.storytellingwithdata.com/blog", 6),
        ],
    },
    "excel": {
        "name": "Spreadsheets", "category": "Data", "stage": 1, "effort": 30, "demand": 3,
        "aliases": ["excel", "google sheets", "pivot tables"],
        "blurb": "Pivot tables, lookups and quick modelling.",
        "why": "Business teams still run on spreadsheets; fluency shortens the path from question to answer.",
        "resources": [R("Excel training", "Microsoft Learn", "https://support.microsoft.com/en-us/excel", 10)],
    },
    "etl": {
        "name": "Data Pipelines", "category": "Data", "stage": 3, "effort": 70, "demand": 4,
        "aliases": ["etl", "airflow", "dbt", "data engineering"],
        "blurb": "Reliable ingestion, transformation and orchestration.",
        "why": "Analysts who can build pipelines stop waiting on other teams - a fast route to seniority.",
        "resources": [
            R("dbt Fundamentals", "dbt Labs", "https://learn.getdbt.com/", 12),
            R("Airflow Tutorial", "Apache", "https://airflow.apache.org/docs/apache-airflow/stable/tutorial/", 8),
        ],
    },
    "spark": {
        "name": "Spark & Big Data", "category": "Data", "stage": 3, "effort": 90, "demand": 3,
        "aliases": ["pyspark", "databricks", "big data"],
        "blurb": "Distributed processing for datasets that don't fit in memory.",
        "why": "Required in larger data platforms; valuable once data volume becomes the bottleneck.",
        "resources": [R("Spark docs", "Apache", "https://spark.apache.org/docs/latest/", 15)],
    },
    "bi-tools": {
        "name": "BI Tools", "category": "Data", "stage": 2, "effort": 35, "demand": 4,
        "aliases": ["tableau", "looker", "power bi", "metabase"],
        "blurb": "Self-serve reporting and semantic layers.",
        "why": "BI ownership lets analysts multiply their impact across a company.",
        "resources": [
            R("Tableau Free Training", "Tableau", "https://www.tableau.com/learn/training", 10),
            R("Looker Studio Help", "Google", "https://support.google.com/looker-studio", 5),
        ],
    },
    "scikit-learn": {
        "name": "Classical ML", "category": "ML/AI", "stage": 2, "effort": 80, "demand": 5,
        "aliases": ["sklearn", "machine learning", "regression", "classification"],
        "blurb": "Feature engineering, model selection and evaluation.",
        "why": "Most production ML is still gradient boosting and regression, not deep learning.",
        "resources": [
            R("scikit-learn User Guide", "scikit-learn", "https://scikit-learn.org/stable/user_guide.html", 20),
            R("Kaggle Intro to ML", "Kaggle", "https://www.kaggle.com/learn/intro-to-machine-learning", 6),
        ],
    },
    "deep-learning": {
        "name": "Deep Learning", "category": "ML/AI", "stage": 3, "effort": 110, "demand": 4,
        "aliases": ["neural networks", "dl", "transformers"],
        "blurb": "Neural network fundamentals, training loops and regularisation.",
        "why": "Needed for vision, speech and modern NLP work; also the conceptual base for LLMs.",
        "resources": [
            R("Practical Deep Learning", "fast.ai", "https://course.fast.ai/", 40),
            R("Deep Learning Specialization", "DeepLearning.AI", "https://www.coursera.org/specializations/deep-learning", 60),
        ],
    },
    "pytorch": {
        "name": "PyTorch", "category": "ML/AI", "stage": 3, "effort": 70, "demand": 4,
        "aliases": ["torch", "tensorflow"],
        "blurb": "Building, training and debugging models in code.",
        "why": "PyTorch is the default framework in research and most applied ML teams.",
        "resources": [R("PyTorch Tutorials", "PyTorch", "https://pytorch.org/tutorials/", 20)],
    },
    "nlp": {
        "name": "NLP", "category": "ML/AI", "stage": 3, "effort": 70, "demand": 4,
        "aliases": ["natural language processing", "text classification", "embeddings"],
        "blurb": "Text representation, classification and retrieval.",
        "why": "Almost every LLM product needs retrieval, classification or evaluation of text.",
        "resources": [R("Hugging Face NLP Course", "Hugging Face", "https://huggingface.co/learn/nlp-course", 25)],
    },
    "llm-apps": {
        "name": "LLM Application Engineering", "category": "ML/AI", "stage": 3, "effort": 60, "demand": 5,
        "aliases": ["llm", "rag", "langchain", "agents", "prompt engineering", "genai"],
        "blurb": "Prompting, tool calling, RAG and agent orchestration.",
        "why": "The fastest-growing skill cluster in 2025 job posts; also the core of this product.",
        "resources": [
            R("Building LLM Apps", "DeepLearning.AI", "https://www.deeplearning.ai/short-courses/", 12),
            R("OpenAI Cookbook", "OpenAI", "https://cookbook.openai.com/", 10),
        ],
    },
    "mlops": {
        "name": "MLOps", "category": "ML/AI", "stage": 3, "effort": 80, "demand": 4,
        "aliases": ["model deployment", "ml pipeline", "model monitoring"],
        "blurb": "Shipping, versioning and monitoring models in production.",
        "why": "The gap between a notebook and a product is MLOps - and that gap is where most ML hires fail.",
        "resources": [R("MLOps Zoomcamp", "DataTalksClub", "https://github.com/DataTalksClub/mlops-zoomcamp", 40)],
    },
    "model-eval": {
        "name": "Model Evaluation", "category": "ML/AI", "stage": 3, "effort": 40, "demand": 4,
        "aliases": ["evaluation", "metrics", "benchmarking", "llm eval"],
        "blurb": "Choosing metrics, building eval sets and detecting regressions.",
        "why": "Evaluation is the bottleneck for trustworthy AI; teams are hiring for it explicitly.",
        "resources": [R("Hugging Face Cookbook", "Hugging Face", "https://huggingface.co/learn/cookbook", 8)],
    },
    "linux": {
        "name": "Linux", "category": "Cloud/DevOps", "stage": 1, "effort": 50, "demand": 5,
        "aliases": ["unix", "ubuntu", "server administration"],
        "blurb": "Processes, permissions, filesystems and networking basics.",
        "why": "Nearly all production servers run Linux; troubleshooting starts here.",
        "resources": [
            R("Linux Journey", "Linux Journey", "https://linuxjourney.com/", 15),
            R("OverTheWire Bandit", "OverTheWire", "https://overthewire.org/wargames/bandit/", 10),
        ],
    },
    "docker": {
        "name": "Docker & Containers", "category": "Cloud/DevOps", "stage": 2, "effort": 40, "demand": 5,
        "aliases": ["containers", "containerisation"],
        "blurb": "Packaging applications into reproducible images.",
        "why": "Containers are the unit of deployment in almost every modern stack.",
        "resources": [R("Docker Getting Started", "Docker", "https://docs.docker.com/get-started/", 10)],
    },
    "kubernetes": {
        "name": "Kubernetes", "category": "Cloud/DevOps", "stage": 3, "effort": 90, "demand": 4,
        "aliases": ["k8s", "helm", "orchestration"],
        "blurb": "Orchestrating containers at scale.",
        "why": "Kubernetes is the default orchestration layer for larger platform teams.",
        "resources": [R("Kubernetes Basics", "Kubernetes", "https://kubernetes.io/docs/tutorials/kubernetes-basics/", 15)],
    },
    "ci-cd": {
        "name": "CI/CD", "category": "Cloud/DevOps", "stage": 2, "effort": 40, "demand": 5,
        "aliases": ["github actions", "jenkins", "gitlab ci", "pipelines"],
        "blurb": "Automated build, test and deploy pipelines.",
        "why": "CI/CD is how teams ship safely; it is a standard DevOps interview topic.",
        "resources": [R("GitHub Actions docs", "GitHub", "https://docs.github.com/en/actions", 10)],
    },
    "cloud": {
        "name": "Cloud Fundamentals", "category": "Cloud/DevOps", "stage": 2, "effort": 70, "demand": 5,
        "aliases": ["aws", "azure", "gcp", "cloud computing"],
        "blurb": "Compute, storage, networking and IAM on a major provider.",
        "why": "Cloud literacy is now assumed across engineering roles, not just DevOps.",
        "resources": [
            R("AWS Cloud Practitioner Essentials", "AWS Skill Builder", "https://explore.skillbuilder.aws/", 20),
            R("Google Cloud Skills Boost", "Google", "https://www.cloudskillsboost.google/", 20),
        ],
    },
    "terraform": {
        "name": "Infrastructure as Code", "category": "Cloud/DevOps", "stage": 3, "effort": 50, "demand": 4,
        "aliases": ["iac", "terraform", "pulumi"],
        "blurb": "Declarative, reviewable infrastructure.",
        "why": "IaC separates hobby deployments from reproducible production environments.",
        "resources": [R("Terraform Tutorials", "HashiCorp", "https://developer.hashicorp.com/terraform/tutorials", 12)],
    },
    "monitoring": {
        "name": "Observability", "category": "Cloud/DevOps", "stage": 3, "effort": 45, "demand": 4,
        "aliases": ["monitoring", "prometheus", "grafana", "logging", "tracing"],
        "blurb": "Metrics, logs, traces and actionable alerts.",
        "why": "You cannot operate what you cannot see; observability is core to on-call confidence.",
        "resources": [R("Prometheus docs", "Prometheus", "https://prometheus.io/docs/introduction/overview/", 10)],
    },
    "networking": {
        "name": "Networking", "category": "Cloud/DevOps", "stage": 1, "effort": 60, "demand": 4,
        "aliases": ["tcp/ip", "dns", "http", "subnets"],
        "blurb": "How packets, DNS, TLS and HTTP actually move.",
        "why": "Debugging distributed systems is mostly debugging the network.",
        "resources": [
            R("Computer Networking course", "Stanford Online", "https://online.stanford.edu/courses/cs144-introduction-computer-networking", 25),
            R("Networking Basics", "Cisco Networking Academy", "https://www.netacad.com/", 20),
        ],
    },
    "security-fundamentals": {
        "name": "Security Fundamentals", "category": "Security", "stage": 1, "effort": 50, "demand": 5,
        "aliases": ["infosec", "cia triad", "risk"],
        "blurb": "Threats, controls, risk and defence in depth.",
        "why": "The conceptual base for every security role and a hiring filter for analysts.",
        "resources": [
            R("CompTIA Security+ objectives", "CompTIA", "https://www.comptia.org/certifications/security", 20),
            R("OWASP Top 10", "OWASP", "https://owasp.org/www-project-top-ten/", 6),
        ],
    },
    "siem": {
        "name": "SIEM & Log Analysis", "category": "Security", "stage": 2, "effort": 50, "demand": 4,
        "aliases": ["splunk", "sentinel", "elk", "log analysis"],
        "blurb": "Detecting patterns in security telemetry.",
        "why": "SOC analyst day-one work is triage inside a SIEM.",
        "resources": [
            R("Splunk Free Training", "Splunk", "https://www.splunk.com/en_us/training/free-courses/overview.html", 15),
            R("TryHackMe SOC Level 1", "TryHackMe", "https://tryhackme.com/path/outline/soclevel1", 30),
        ],
    },
    "incident-response": {
        "name": "Incident Response", "category": "Security", "stage": 2, "effort": 45, "demand": 4,
        "aliases": ["ir", "forensics", "triage"],
        "blurb": "Detect, contain, eradicate, recover and learn.",
        "why": "Incident response is the operational core of security teams.",
        "resources": [R("Incident Response Plan", "CISA", "https://www.cisa.gov/resources-tools/resources/incident-response-plan", 8)],
    },
    "threat-modeling": {
        "name": "Threat Modelling", "category": "Security", "stage": 3, "effort": 35, "demand": 3,
        "aliases": ["stride", "attack surface"],
        "blurb": "Systematically finding design-level weaknesses.",
        "why": "Shifting security left requires engineers who can reason about design, not just tools.",
        "resources": [R("Threat Modeling", "OWASP", "https://owasp.org/www-community/Threat_Modeling", 6)],
    },
    "cryptography": {
        "name": "Applied Cryptography", "category": "Security", "stage": 3, "effort": 45, "demand": 2,
        "aliases": ["encryption", "tls", "pki"],
        "blurb": "Encryption, hashing, signatures and key management.",
        "why": "Useful for product security and compliance work; rarely a day-one requirement.",
        "resources": [R("Cryptography I", "Stanford / Coursera", "https://www.coursera.org/learn/crypto", 30)],
    },
    "compliance": {
        "name": "Compliance & Governance", "category": "Security", "stage": 3, "effort": 35, "demand": 3,
        "aliases": ["soc2", "iso 27001", "gdpr", "nist"],
        "blurb": "Turning regulation into repeatable controls.",
        "why": "Security programmes are judged by auditors; governance experience unlocks senior roles.",
        "resources": [R("NIST Cybersecurity Framework", "NIST", "https://www.nist.gov/cyberframework", 6)],
    },
    "user-research": {
        "name": "User Research", "category": "Product", "stage": 2, "effort": 40, "demand": 4,
        "aliases": ["customer interviews", "discovery", "ux research"],
        "blurb": "Interviews, synthesis and problem validation.",
        "why": "The difference between a feature and a product is evidence that someone needs it.",
        "resources": [R("NN/g research articles", "Nielsen Norman Group", "https://www.nngroup.com/articles/", 8)],
    },
    "roadmapping": {
        "name": "Roadmapping & Prioritisation", "category": "Product", "stage": 2, "effort": 35, "demand": 5,
        "aliases": ["product strategy", "rice", "backlog", "okrs"],
        "blurb": "Sequencing work against outcomes and constraints.",
        "why": "This is the visible output of a PM; interview loops test prioritisation judgement.",
        "resources": [
            R("Product School blog", "Product School", "https://productschool.com/blog", 6),
            R("Prioritisation frameworks", "Atlassian", "https://www.atlassian.com/agile/product-management/prioritization-frameworks", 3),
        ],
    },
    "analytics-product": {
        "name": "Product Analytics", "category": "Product", "stage": 2, "effort": 40, "demand": 4,
        "aliases": ["amplitude", "mixpanel", "funnels", "retention"],
        "blurb": "Instrumentation, funnels and retention analysis.",
        "why": "PMs are expected to defend decisions with product data, not opinions.",
        "resources": [R("Product Analytics Guide", "Amplitude", "https://amplitude.com/blog/product-analytics", 5)],
    },
    "stakeholder": {
        "name": "Stakeholder Management", "category": "Product", "stage": 2, "effort": 30, "demand": 5,
        "aliases": ["alignment", "influence"],
        "blurb": "Aligning engineering, design and business around a decision.",
        "why": "Most PM interviews assess how you handle disagreement and competing incentives.",
        "resources": [R("Stakeholder Management", "MindTools", "https://www.mindtools.com/", 4)],
    },
    "agile": {
        "name": "Agile Delivery", "category": "Product", "stage": 1, "effort": 25, "demand": 4,
        "aliases": ["scrum", "kanban", "sprint"],
        "blurb": "Iterative delivery, backlog hygiene and ceremonies that earn their keep.",
        "why": "Most tech organisations run some flavour of agile; fluency speeds up onboarding.",
        "resources": [R("The Scrum Guide", "Scrum.org", "https://scrumguides.org/", 4)],
    },
    "experimentation": {
        "name": "Experimentation", "category": "Product", "stage": 3, "effort": 45, "demand": 4,
        "aliases": ["a/b testing", "ab tests", "causal inference"],
        "blurb": "Designing and reading controlled experiments.",
        "why": "Experimentation separates teams that guess from teams that learn.",
        "resources": [R("Trustworthy Online Experiments", "Kohavi et al.", "https://experimentguide.com/", 10)],
    },
    "figma": {
        "name": "Figma", "category": "Design", "stage": 1, "effort": 40, "demand": 5,
        "aliases": ["ui design tool"],
        "blurb": "Component libraries, auto-layout and handoff.",
        "why": "Figma is the industry-standard design tool and a baseline portfolio requirement.",
        "resources": [
            R("Figma Learn", "Figma", "https://help.figma.com/hc/en-us", 12),
            R("Figma YouTube", "Figma", "https://www.youtube.com/@Figma", 8),
        ],
    },
    "ux-research": {
        "name": "UX Research", "category": "Design", "stage": 2, "effort": 45, "demand": 4,
        "aliases": ["usability", "user interviews", "personas"],
        "blurb": "Understanding user behaviour before designing.",
        "why": "Design decisions need evidence; research skills make your portfolio defensible.",
        "resources": [R("Which UX research methods", "Nielsen Norman Group", "https://www.nngroup.com/articles/which-ux-research-methods/", 6)],
    },
    "interaction-design": {
        "name": "Interaction Design", "category": "Design", "stage": 2, "effort": 50, "demand": 4,
        "aliases": ["ixd", "flows", "wireframes"],
        "blurb": "Flows, states, feedback and error handling.",
        "why": "The craft layer of UX: how an interface behaves over time.",
        "resources": [R("Interaction Design literature", "IxDF", "https://www.interaction-design.org/literature", 10)],
    },
    "visual-design": {
        "name": "Visual Design", "category": "Design", "stage": 2, "effort": 50, "demand": 3,
        "aliases": ["typography", "colour", "layout", "branding"],
        "blurb": "Type, colour, spacing and hierarchy.",
        "why": "Visual polish affects trust and is judged instantly in portfolio reviews.",
        "resources": [R("Refactoring UI", "Adam Wathan & Steve Schoger", "https://www.refactoringui.com/", 8)],
    },
    "design-systems": {
        "name": "Design Systems", "category": "Design", "stage": 3, "effort": 45, "demand": 4,
        "aliases": ["component library", "tokens", "storybook"],
        "blurb": "Tokens, components and documentation that scale a product.",
        "why": "Design systems work is a proven route from mid to senior product design.",
        "resources": [R("Design Systems 101", "Nielsen Norman Group", "https://www.nngroup.com/articles/design-systems-101/", 5)],
    },
    "prototyping": {
        "name": "Prototyping", "category": "Design", "stage": 2, "effort": 30, "demand": 4,
        "aliases": ["prototype", "clickable prototype"],
        "blurb": "Testing ideas cheaply before engineering.",
        "why": "Prototypes are how designers de-risk decisions and communicate intent.",
        "resources": [R("Figma prototyping", "Figma", "https://help.figma.com/hc/en-us/articles/360040314193", 5)],
    },
    "usability-testing": {
        "name": "Usability Testing", "category": "Design", "stage": 3, "effort": 30, "demand": 3,
        "aliases": ["user testing", "moderated tests"],
        "blurb": "Running sessions that surface real friction.",
        "why": "Five users will find most usability problems; this skill turns opinions into evidence.",
        "resources": [R("Usability Testing 101", "Nielsen Norman Group", "https://www.nngroup.com/articles/usability-testing-101/", 4)],
    },
    "communication": {
        "name": "Communication", "category": "Professional", "stage": 1, "effort": 25, "demand": 5,
        "aliases": ["presentation", "writing", "storytelling"],
        "blurb": "Explaining technical work to non-technical stakeholders.",
        "why": "The highest-leverage skill in every role: good work that cannot be explained does not get funded.",
        "resources": [
            R("Technical Writing", "Google", "https://developers.google.com/tech-writing", 8),
            R("Toastmasters", "Toastmasters", "https://www.toastmasters.org/", 12),
        ],
    },
    "technical-writing": {
        "name": "Technical Writing", "category": "Professional", "stage": 2, "effort": 25, "demand": 4,
        "aliases": ["documentation", "docs", "rfc"],
        "blurb": "Design docs, READMEs and decision records.",
        "why": "Written artefacts are how engineering decisions survive beyond the meeting.",
        "resources": [R("Google Technical Writing", "Google", "https://developers.google.com/tech-writing", 8)],
    },
    "problem-solving": {
        "name": "Structured Problem Solving", "category": "Professional", "stage": 1, "effort": 20, "demand": 5,
        "aliases": ["debugging", "analytical thinking", "root cause"],
        "blurb": "Decomposing ambiguous problems into testable steps.",
        "why": "Every interview loop is, at heart, a test of structured thinking.",
        "resources": [R("How to Solve It (summary)", "George Polya", "https://en.wikipedia.org/wiki/How_to_Solve_It", 3)],
    },
    "collaboration": {
        "name": "Collaboration", "category": "Professional", "stage": 1, "effort": 20, "demand": 5,
        "aliases": ["teamwork", "code review", "pairing"],
        "blurb": "Working effectively in cross-functional teams.",
        "why": "Reference checks and behavioural rounds focus on how you work with others.",
        "resources": [R("Google code review guidelines", "Google", "https://google.github.io/eng-practices/review/", 3)],
    },
}


# ---------------------------------------------------------------------------
# Role profiles: required = (target proficiency 0-1, weight 0-1)
# ---------------------------------------------------------------------------
ROLES: dict[str, dict] = {
    "data-scientist": {
        "title": "Data Scientist", "icon": "chart",
        "summary": "Turns messy data into models and decisions, then defends them to stakeholders.",
        "outlook": "Strong demand, but the entry bar has risen: portfolios now need end-to-end projects, not just notebooks.",
        "required": {
            "python": (0.9, 1.0), "sql": (0.9, 1.0), "statistics": (0.9, 1.0),
            "pandas": (0.9, 0.9), "scikit-learn": (0.9, 0.9), "data-viz": (0.65, 0.7),
            "experimentation": (0.65, 0.6), "communication": (0.65, 0.7),
            "deep-learning": (0.65, 0.5), "mlops": (0.35, 0.4),
        },
        "certifications": ["Google Advanced Data Analytics", "AWS Certified Data Engineer", "Databricks Certified Associate"],
        "projects": [
            "End-to-end churn model with a cost-sensitive threshold and a written recommendation memo",
            "A/B test analysis with power calculation, guardrail metrics and an executive one-pager",
            "Retrieval-augmented research assistant with an evaluation set and error analysis",
        ],
    },
    "ml-engineer": {
        "title": "Machine Learning Engineer", "icon": "cpu",
        "summary": "Ships models as reliable services: training pipelines, inference, monitoring and cost control.",
        "outlook": "Very strong demand; employers want evidence you have deployed and monitored a model, not only trained one.",
        "required": {
            "python": (0.9, 1.0), "scikit-learn": (0.9, 0.8), "deep-learning": (0.9, 0.9),
            "pytorch": (0.9, 0.9), "mlops": (0.9, 1.0), "docker": (0.65, 0.7),
            "cloud": (0.65, 0.7), "model-eval": (0.65, 0.7), "sql": (0.65, 0.5),
            "system-design": (0.65, 0.6),
        },
        "certifications": ["AWS Machine Learning Engineer - Associate", "Google Professional ML Engineer", "Azure AI Engineer"],
        "projects": [
            "Model serving API with a latency budget, load test and drift dashboard",
            "Fine-tuned text classifier with an evaluation harness and error taxonomy",
            "Feature store plus a reproducible training pipeline triggered by CI",
        ],
    },
    "frontend-developer": {
        "title": "Frontend Developer", "icon": "layout",
        "summary": "Builds fast, accessible interfaces and the component systems behind them.",
        "outlook": "Stable demand; the differentiator is depth in performance, accessibility and testing rather than framework trivia.",
        "required": {
            "javascript": (0.9, 1.0), "react": (0.9, 1.0), "html-css": (0.9, 0.9),
            "typescript": (0.65, 0.8), "state-management": (0.65, 0.7),
            "testing-frontend": (0.65, 0.7), "accessibility": (0.65, 0.6),
            "performance-web": (0.65, 0.5), "git": (0.65, 0.6),
        },
        "certifications": ["Meta Front-End Developer", "freeCodeCamp JavaScript Algorithms"],
        "projects": [
            "Production-grade dashboard with virtualised tables and a Lighthouse score above 95",
            "Accessible design system with keyboard navigation, tokens and Storybook docs",
            "Offline-first app with optimistic updates and end-to-end Playwright tests",
        ],
    },
    "backend-developer": {
        "title": "Backend Developer", "icon": "server",
        "summary": "Designs APIs and data models that stay correct under load and change.",
        "outlook": "Consistent demand; interviews weight data modelling, testing and debugging over framework knowledge.",
        "required": {
            "python": (0.65, 0.7), "sql": (0.9, 1.0), "rest-api": (0.9, 1.0),
            "databases": (0.9, 0.9), "testing-backend": (0.65, 0.7), "docker": (0.65, 0.6),
            "system-design": (0.65, 0.7), "git": (0.65, 0.6), "cloud": (0.35, 0.4),
            "caching": (0.35, 0.4),
        },
        "certifications": ["AWS Developer - Associate", "Oracle Java SE", "PostgreSQL Associate"],
        "projects": [
            "Multi-tenant REST API with pagination, idempotency keys and integration tests",
            "Event-driven order service with retries, dead-letter queue and observability",
            "Database migration and index-tuning case study with before/after query plans",
        ],
    },
    "fullstack-developer": {
        "title": "Full-Stack Developer", "icon": "layers",
        "summary": "Owns a feature from database schema to polished UI.",
        "outlook": "High demand in startups; breadth gets you hired, one deep specialism gets you promoted.",
        "required": {
            "javascript": (0.9, 1.0), "react": (0.65, 0.8), "nodejs": (0.65, 0.8),
            "sql": (0.65, 0.7), "rest-api": (0.9, 0.9), "html-css": (0.65, 0.7),
            "git": (0.65, 0.6), "typescript": (0.65, 0.6), "docker": (0.35, 0.4),
            "system-design": (0.35, 0.4),
        },
        "certifications": ["Meta Full-Stack Developer", "AWS Cloud Practitioner"],
        "projects": [
            "Full-stack SaaS starter with auth, billing webhook and role-based access",
            "Real-time collaborative tool with WebSockets and conflict handling",
            "Deployed app with CI/CD, error tracking and a public case study",
        ],
    },
    "devops-cloud-engineer": {
        "title": "DevOps / Cloud Engineer", "icon": "cloud",
        "summary": "Makes delivery repeatable and production observable.",
        "outlook": "Strong demand; certifications help clear filters but hands-on incident stories decide offers.",
        "required": {
            "linux": (0.9, 1.0), "docker": (0.9, 1.0), "kubernetes": (0.9, 0.9),
            "ci-cd": (0.9, 0.9), "cloud": (0.9, 1.0), "terraform": (0.65, 0.7),
            "monitoring": (0.65, 0.7), "bash": (0.65, 0.6), "networking": (0.65, 0.6),
            "security-fundamentals": (0.35, 0.4),
        },
        "certifications": ["AWS Solutions Architect - Associate", "CKA", "Terraform Associate"],
        "projects": [
            "One-command environment provisioning with Terraform and remote state",
            "Kubernetes deployment with autoscaling, probes and a rollback demo",
            "Incident runbook plus a dashboard that cuts mean time to detect",
        ],
    },
    "cybersecurity-analyst": {
        "title": "Cybersecurity Analyst", "icon": "shield",
        "summary": "Detects, triages and contains threats, then hardens the system that allowed them.",
        "outlook": "Persistent shortage; SOC roles are the common entry point, with cloud security as the fastest-growing niche.",
        "required": {
            "networking": (0.9, 1.0), "security-fundamentals": (0.9, 1.0), "siem": (0.9, 0.9),
            "incident-response": (0.65, 0.8), "linux": (0.65, 0.7), "python": (0.65, 0.6),
            "threat-modeling": (0.65, 0.6), "compliance": (0.35, 0.4), "cryptography": (0.35, 0.3),
        },
        "certifications": ["CompTIA Security+", "Blue Team Level 1", "SC-200"],
        "projects": [
            "Home SOC with log ingestion, three detection rules and a triage write-up",
            "Threat model and mitigation plan for a public web application",
            "Phishing investigation report with timeline, indicators and containment steps",
        ],
    },
    "product-manager": {
        "title": "Product Manager", "icon": "compass",
        "summary": "Decides what to build, why now, and how success will be measured.",
        "outlook": "Competitive entry; the winning signal is a portfolio of shipped decisions with measurable outcomes.",
        "required": {
            "roadmapping": (0.9, 1.0), "stakeholder": (0.9, 1.0), "communication": (0.9, 0.9),
            "user-research": (0.65, 0.8), "analytics-product": (0.65, 0.8),
            "experimentation": (0.65, 0.7), "agile": (0.65, 0.6),
            "sql": (0.35, 0.4), "technical-writing": (0.65, 0.6),
        },
        "certifications": ["Pragmatic Institute PMC", "Reforge PM Foundations", "Google Project Management"],
        "projects": [
            "Product teardown with a prioritised opportunity backlog and success metrics",
            "Feature spec plus experiment design with guardrail metrics",
            "Launch retrospective showing metric movement and what you would change",
        ],
    },
    "ux-designer": {
        "title": "UX / Product Designer", "icon": "pen",
        "summary": "Researches user problems and designs flows that are usable and buildable.",
        "outlook": "Demand is healthy but portfolio-led; three deep case studies beat ten dribbble shots.",
        "required": {
            "figma": (0.9, 1.0), "ux-research": (0.9, 1.0), "interaction-design": (0.9, 0.9),
            "visual-design": (0.65, 0.8), "prototyping": (0.65, 0.8),
            "design-systems": (0.65, 0.7), "usability-testing": (0.65, 0.6),
            "accessibility": (0.65, 0.5),
        },
        "certifications": ["Google UX Design", "NN/g UX Certification"],
        "projects": [
            "End-to-end case study: research, synthesis, prototype, usability test, iteration",
            "Design system with tokens and documented component states",
            "Accessibility audit and redesign of a real product flow",
        ],
    },
    "data-analyst": {
        "title": "Data Analyst", "icon": "bar",
        "summary": "Answers business questions with SQL, dashboards and clear recommendations.",
        "outlook": "High volume of openings; the differentiator is business framing, not tool count.",
        "required": {
            "sql": (0.9, 1.0), "data-viz": (0.9, 0.9), "excel": (0.9, 0.7),
            "statistics": (0.65, 0.8), "bi-tools": (0.65, 0.7),
            "communication": (0.65, 0.8), "python": (0.35, 0.4), "etl": (0.35, 0.4),
        },
        "certifications": ["Google Data Analytics", "Microsoft Power BI Data Analyst"],
        "projects": [
            "Dashboard that answers three stakeholder questions with documented definitions",
            "Cohort retention analysis with a recommendation and estimated impact",
            "SQL case study: funnel analysis with window functions and data-quality checks",
        ],
    },
}


LEVELS = {"none": 0.0, "beginner": 0.35, "intermediate": 0.65, "advanced": 0.9, "expert": 1.0}

LEVEL_LABELS = {0.0: "Not started", 0.35: "Beginner", 0.65: "Intermediate", 0.9: "Advanced", 1.0: "Expert"}


def skill_name(skill_id: str) -> str:
    return SKILLS.get(skill_id, {}).get("name", skill_id.replace("-", " ").title())


def role_title(role_id: str) -> str:
    return ROLES.get(role_id, {}).get("title", role_id.replace("-", " ").title())


def resolve_skill(raw: str) -> str | None:
    """Map free text or an alias to a canonical skill id."""
    if not raw:
        return None
    key = raw.strip().lower()
    if key in SKILLS:
        return key
    compact = key.replace(" ", "-").replace("_", "-")
    if compact in SKILLS:
        return compact
    for sid, meta in SKILLS.items():
        if key == meta["name"].lower() or compact == meta["name"].lower().replace(" ", "-"):
            return sid
        if key in [a.lower() for a in meta.get("aliases", [])]:
            return sid
    for sid, meta in SKILLS.items():
        haystack = [meta["name"].lower(), *[a.lower() for a in meta.get("aliases", [])]]
        if any(key in h or h in key for h in haystack if len(h) > 2):
            return sid
    return None
