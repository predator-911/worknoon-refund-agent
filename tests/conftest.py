from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))

from app.database import initialize_database
from app.agent.workflow import RefundAgent

@pytest.fixture
def agent(tmp_path: Path) -> RefundAgent:
    path = tmp_path / "test.db"
    initialize_database(path, reset=True)
    return RefundAgent(db_path=path)
