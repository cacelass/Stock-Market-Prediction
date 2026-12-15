# edgebet/utils/paths.py
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = PROJECT_DIR  # Alias para compatibilidad
DATA_DIR = PROJECT_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
INTERIM_DATA_DIR = DATA_DIR / "interim"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
DATA_PROCESSED = PROCESSED_DATA_DIR  # Alias para compatibilidad
MODELS_DIR = PROJECT_DIR / "models"
ARTIFACTS_DIR = MODELS_DIR / "artifacts"
REPORTS_DIR = PROJECT_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
SCALER_FILE = MODELS_DIR / "scaler.pkl"
MODEL_FILE = MODELS_DIR / "rf_model.pkl"
RAW_DATA_FILE = RAW_DATA_DIR / "data.csv"



_dirs_created = False


def ensure_dirs() -> None:
    global _dirs_created
    if _dirs_created:
        return
    for dir_path in [
        RAW_DATA_DIR,
        INTERIM_DATA_DIR,
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        ARTIFACTS_DIR,
        FIGURES_DIR,

    ]:
        dir_path.mkdir(parents=True, exist_ok=True)
    _dirs_created = True


ensure_dirs()


# Missing constants for test compatibility
DATA_RAW = RAW_DATA_DIR  # alias
RAW_DATA_DIR = DATA_DIR / "raw"  # ensure defined


def model_version_string(
    dataset_hash: str = "",
    git_commit: str = "",
    seed: int | None = None,
    config_hash: str = "",
) -> str:
    """Compone la versión del modelo con las partes de procedencia disponibles.

    Sin argumentos devuelve "0.0.0" (compatibilidad con modelos legacy).
    Determinista: mismas entradas → misma cadena.
    """
    parts: list[str] = []
    if dataset_hash:
        parts.append(f"data={dataset_hash[:12]}")
    if git_commit:
        parts.append(f"git={git_commit[:8]}")
    if seed is not None:
        parts.append(f"seed={seed}")
    if config_hash:
        parts.append(f"config={config_hash[:12]}")
    return "|".join(parts) if parts else "0.0.0"
