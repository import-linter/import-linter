import pytest

from importlinter.application.app_config import settings


@pytest.fixture(autouse=True)
def restore_settings():
    """
    Undo any settings.configure() calls made during a test, so that tests don't leak
    fakes into each other (or into tests that rely on the real adapters).
    """
    original_config = settings._config.copy()
    yield
    settings._config.clear()
    settings._config.update(original_config)
