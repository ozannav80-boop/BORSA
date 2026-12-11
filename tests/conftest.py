"""Ortak test ayarları: proje kökünü yola ekler, sabit veri ve eski/ kopyası fixture'ları."""
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
for _yol in (_TESTS.parent, _TESTS):
    if str(_yol) not in sys.path:
        sys.path.insert(0, str(_yol))

from yardimci import eski_modul, sabit_ohlcv  # noqa: E402


@pytest.fixture
def ohlcv():
    return sabit_ohlcv()


@pytest.fixture(scope="session")
def eski_panel():
    return eski_modul("yatirim_paneli.py", "eski_yatirim_paneli")


@pytest.fixture(scope="session")
def eski_ha():
    return eski_modul("hisse_analiz.py", "eski_hisse_analiz")
