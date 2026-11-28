"""Architecture rules that keep the business logic independent of infrastructure.

`copilot_domain` holds the underwriting rules (installment, DBR, eligibility,
fairness). It must stay plain Python so it can be tested without a database,
an LLM or a vector store, and so swapping any of those never changes a credit
decision. These tests fail the build if someone imports infrastructure there.
"""

import ast
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parent.parent / "copilot_domain"

# Top-level packages the domain must never import.
FORBIDDEN = {
    "django",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "chromadb",
    "sentence_transformers",
    "google",  # google-genai (Gemini)
    "pdfplumber",
    "requests",
    "httpx",
    # Our own infrastructure layers.
    "config",
    "apps",
    "llm",
}


def imported_top_level_modules(source: str) -> set[str]:
    """Return the first part of every module a Python file imports."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def test_domain_package_exists():
    assert (DOMAIN_DIR / "__init__.py").is_file()


def test_domain_does_not_import_infrastructure():
    violations = []
    for path in sorted(DOMAIN_DIR.rglob("*.py")):
        bad = imported_top_level_modules(path.read_text()) & FORBIDDEN
        if bad:
            violations.append(f"{path.relative_to(DOMAIN_DIR.parent)}: {sorted(bad)}")

    assert not violations, "copilot_domain must stay pure Python:\n" + "\n".join(violations)


def test_import_scanner_catches_forbidden_imports():
    """Guard the guard: the scanner must see both import styles."""
    source = "import django.db\nfrom chromadb.api import Client\nfrom . import rules\n"
    assert imported_top_level_modules(source) == {"django", "chromadb"}
