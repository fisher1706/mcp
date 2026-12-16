import sys
from pathlib import Path

import pytest

# Make the `src/` layout importable (e.g. `import mcp_server`) without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


@pytest.fixture
def anyio_backend() -> str:
    # Async tests use the anyio pytest plugin (shipped with anyio, an `mcp` dependency).
    return "asyncio"
