"""Read the CV you drop in the cv/ folder and turn it into search terms and a match score.

Everything happens locally; the CV text is never sent anywhere. Only the job titles
chosen as search keywords are sent to the job APIs, like any search you type by hand.
"""

from __future__ import annotations

import base64
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from jobtracker.config import CV_DIR

EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

TITLES = [
    "software engineer", "software developer", "backend developer", "back-end developer", "frontend developer",
    "front-end developer", "full stack developer", "full-stack developer", "web developer", "mobile developer",
    "devops engineer", "site reliability engineer", "cloud engineer", "platform engineer", "data engineer",
    "data scientist", "data analyst", "business analyst", "machine learning engineer", "qa engineer", "test engineer",
    "security analyst", "security engineer", "soc analyst", "cybersecurity analyst", "penetration tester",
    "information security", "grc analyst", "compliance analyst", "network engineer", "systems administrator",
    "system administrator", "it support", "helpdesk", "solutions architect", "technical consultant",
    "functional consultant", "erp consultant", "product manager", "project manager", "scrum master",
    "product designer", "ux designer", "ui designer", "graphic designer", "technical writer",
    "marketing manager", "digital marketing", "seo specialist", "content writer", "social media manager",
    "account manager", "sales representative", "customer success", "customer support", "operations manager",
    "hr manager", "recruiter", "accountant", "financial analyst", "controller", "auditor",
    "analista de seguridad", "ingeniero de seguridad", "analista de datos", "desarrollador", "consultor",
    "administrador de sistemas", "jefe de proyecto", "analista funcional",
]
SKILLS = [
    "python", "java", "javascript", "typescript", "c#", "c++", "go", "golang", "rust", "php", "ruby", "swift", "kotlin",
    "sql", "postgresql", "mysql", "mongodb", "redis", "react", "angular", "vue", "node.js", "django", "flask", "spring",
    ".net", "docker", "kubernetes", "terraform", "ansible", "aws", "azure", "gcp", "linux", "git", "ci/cd", "jenkins",
    "pandas", "spark", "airflow", "tableau", "power bi", "excel", "machine learning", "tensorflow", "pytorch",
    "siem", "splunk", "sentinel", "edr", "firewall", "vulnerability", "pentest", "penetration testing", "iso 27001",
    "nist", "soc 2", "gdpr", "risk assessment", "incident response", "threat hunting", "owasp", "nessus", "wireshark",
    "active directory", "microsoft 365", "dynamics 365", "business central", "al language", "sap", "salesforce",
    "jira", "agile", "scrum", "figma", "photoshop", "seo", "google analytics", "crm", "hubspot", "quickbooks",
    "api", "rest", "graphql", "microservices", "networking", "tcp/ip", "bash", "powershell",
]


def find_cv() -> Path | None:
    """The most recently modified CV file in the cv/ folder."""
    CV_DIR.mkdir(parents=True, exist_ok=True)
    files = [p for p in CV_DIR.iterdir() if p.suffix.lower() in EXTENSIONS and not p.name.startswith(".")]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def save_upload(filename: str, data_b64: str) -> Path:
    """Store an uploaded CV in cv/. Only a plain file name and a known extension are accepted."""
    name = Path(filename.replace("\\", "/")).name.strip()
    name = re.sub(r"[^\w .()-]", "_", name)
    if not name or name.startswith(".") or Path(name).suffix.lower() not in EXTENSIONS:
        raise ValueError("Please choose a PDF, DOCX, TXT or MD file.")
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except ValueError:
        raise ValueError("The file could not be read.")
    if not raw or len(raw) > 10 * 1024 * 1024:
        raise ValueError("The file is empty or larger than 10 MB.")
    CV_DIR.mkdir(parents=True, exist_ok=True)
    target = CV_DIR / name
    target.write_bytes(raw)
    return target


def read_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError("Reading PDFs needs pypdf: run  python -m pip install pypdf  (or use a .docx/.txt CV).")
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    if suffix == ".docx":
        with zipfile.ZipFile(path) as z:
            root = ElementTree.fromstring(z.read("word/document.xml"))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        return "\n".join("".join(t.text or "" for t in p.iter(ns + "t")) for p in root.iter(ns + "p"))
    return path.read_text(encoding="utf-8", errors="replace")


def _present(term: str, text: str) -> int:
    pattern = r"(?<![\w+#.])" + re.escape(term) + r"(?![\w+#])"
    return len(re.findall(pattern, text))


def extract(text: str) -> dict:
    folded = text.lower()
    titles = sorted(((t, _present(t, folded)) for t in TITLES), key=lambda x: -x[1])
    skills = sorted(((s, _present(s, folded)) for s in SKILLS), key=lambda x: -x[1])
    return {
        "titles": [t for t, n in titles if n][:8],
        "skills": [s for s, n in skills if n][:40],
    }


_cache: dict = {}


def profile() -> dict:
    """Profile of the current CV file, cached until the file changes."""
    path = find_cv()
    if not path:
        return {"file": None, "titles": [], "skills": [], "error": None, "folder": str(CV_DIR)}
    key = (path, path.stat().st_mtime)
    if _cache.get("key") != key:
        try:
            data = {**extract(read_text(path)), "error": None}
        except Exception as exc:
            data = {"titles": [], "skills": [], "error": str(exc)}
        _cache.update(key=key, data={**data, "file": path.name, "folder": str(CV_DIR)})
    return _cache["data"]


def match(job: dict, skills: list[str]) -> list[str]:
    """CV skills that the listing mentions."""
    text = f"{job['title']} {job.get('snippet', '')}".lower()
    return [s for s in skills if _present(s, text)]
