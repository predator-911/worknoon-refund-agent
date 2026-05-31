from pathlib import Path

# APP_ROOT is /app in containers and <repository>/backend during local execution.
APP_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = APP_ROOT.parent
DATA_DIR = APP_ROOT / "data" if (APP_ROOT / "data").exists() else REPOSITORY_ROOT / "data"
DATABASE_PATH = APP_ROOT / "storage" / "worknoon.db"
POLICY_PATH = DATA_DIR / "refund_policy.txt"
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
