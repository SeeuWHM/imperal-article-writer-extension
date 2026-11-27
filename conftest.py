"""Root conftest for article-writer-extension test suite.

Ensures imperal_sdk (unpacked 6.12.0) and test dependencies (pytest-asyncio)
are resolvable across any python/pytest runner environment.
"""
from __future__ import annotations

import sys
from pathlib import Path

_here = Path(__file__).resolve().parent

# 1. Unpacked SDK 6.12.0 if available
_sdk_inspect = Path("/tmp/sdk_inspect/unpacked")
if _sdk_inspect.exists() and str(_sdk_inspect) not in sys.path:
    sys.path.insert(0, str(_sdk_inspect))

# 2. Local venv site-packages if present (holds pytest-asyncio, etc.)
# Appended at the end so Python 3.14 loads native ABI packages (like pydantic-core)
# from user/system site-packages first, falling back to venv for pytest_asyncio.
for venv_site in _here.glob(".venv*/lib/python*/site-packages"):
    if venv_site.exists() and str(venv_site) not in sys.path:
        sys.path.append(str(venv_site))

# 3. Extension root itself
if str(_here) not in sys.path:
    sys.path.insert(0, str(_here))

pytest_plugins = ["pytest_asyncio"]
