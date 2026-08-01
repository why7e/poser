from pathlib import Path
from app.config import ModelConfig, ModelVariant, MODELS_DIR

# check that resolve_path returns the explicit path when model_path is set
def test_model_config_resolve_path_returns_explicit_path_when_set():
    custom_path = Path("/custom/path/model.task")
    config = ModelConfig(model_path=custom_path)

    assert config.resolve_path() == custom_path

# check that resolve_path constructs the correct path from variant when model_path is None
def test_model_config_resolve_path_constructs_from_variant():
    config = ModelConfig(variant=ModelVariant.FULL)

    assert config.resolve_path() == MODELS_DIR / "pose_landmarker_full.task"