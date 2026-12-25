"""Isolate tests from the developer's database, index, credentials and .env file."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Set before the package is imported. load_dotenv never overrides existing variables,
# so these also win over a local .env and no test can reach a real service.
_WORKSPACE = Path(tempfile.mkdtemp(prefix="oss-agent-tests-"))
os.environ.update(
    DATABASE_PATH=str(_WORKSPACE / "agent.db"),
    RAG_DB_DIR=str(_WORKSPACE / "rag_db"),
    RAG_CORPUS_DIR="data/corpus",
    EMBED_PROVIDER="local",
    LLM_PROVIDER="none",
    DRY_RUN="true",
    AUTO_APPROVAL="false",
)
for _name in (
    "REDDIT_CLIENT_ID",
    "REDDIT_CLIENT_SECRET",
    "REDDIT_USERNAME",
    "REDDIT_PASSWORD",
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "CHROMA_HOST",
    "CHROMA_API_KEY",
):
    os.environ[_name] = ""


@pytest.fixture(scope="session", autouse=True)
def _run_in_workspace():
    """monitoring/observability.py writes to ./logs, which is tracked in Git, so run elsewhere.

    This is a fixture because changing folder on import would stop pytest finding `testpaths`.
    """
    previous = Path.cwd()
    os.chdir(_WORKSPACE)
    yield
    os.chdir(previous)


@pytest.fixture(scope="session")
def rag():
    """A RAG tool over the real project docs."""
    from oss_community_agent.tools.rag import RAGTool

    return RAGTool()


@pytest.fixture
def workflow(tmp_path, rag):
    """A workflow with its own empty database."""
    from oss_community_agent.ui.utils.approval_workflow import ApprovalWorkflow
    from oss_community_agent.ui.utils.database import DatabaseManager

    return ApprovalWorkflow(db=DatabaseManager(str(tmp_path / "test.db")), rag_tool=rag)
