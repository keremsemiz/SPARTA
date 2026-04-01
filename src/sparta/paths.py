from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PACKAGE_ROOT.parent
REPO_ROOT = SRC_ROOT.parent
DB_PATH = REPO_ROOT / "sparta_data.db"
FLASK_SESSION_DIR = REPO_ROOT / "flask_session"
ASSETS_DIR = REPO_ROOT / "assets"
STATIC_DIR = REPO_ROOT / "static"
TEMPLATES_DIR = REPO_ROOT / "templates"
