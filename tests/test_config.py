import os
import importlib

def test_default_backend_is_mock():
    os.environ.pop("SEED_BACKEND", None)
    import config
    importlib.reload(config)
    assert config.SEED_BACKEND == "mock"

def test_backend_from_env():
    os.environ["SEED_BACKEND"] = "seed-mini"
    import config
    importlib.reload(config)
    assert config.SEED_BACKEND == "seed-mini"
    os.environ["SEED_BACKEND"] = "mock"
    importlib.reload(config)
