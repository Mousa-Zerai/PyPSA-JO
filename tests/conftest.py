# SPDX-License-Identifier: MIT
"""Shared test setup: run from the repo root, import scripts/ as modules."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(autouse=True)
def _repo_root():
    """Scripts use paths relative to the repo root (data/jordan/..., config/...)."""
    old = os.getcwd()
    os.chdir(ROOT)
    yield
    os.chdir(old)
