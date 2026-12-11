"""Modüller hatasız içe aktarılabilmeli."""
import importlib

import pytest


@pytest.mark.parametrize("ad", ["gostergeler", "veri", "motor", "hisse_analiz", "yatirim_paneli", "olcum"])
def test_import(ad):
    importlib.import_module(ad)


def test_gostergeler_streamlit_gerektirmez():
    import ast
    from pathlib import Path
    kaynak = (Path(__file__).resolve().parent.parent / "gostergeler.py").read_text(encoding="utf-8")
    moduller = {a.name for n in ast.walk(ast.parse(kaynak)) if isinstance(n, ast.Import) for a in n.names}
    moduller |= {n.module for n in ast.walk(ast.parse(kaynak)) if isinstance(n, ast.ImportFrom)}
    assert moduller <= {"numpy", "pandas"}
