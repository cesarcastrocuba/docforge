"""docforge.design must import first, before diagramforge, without an import cycle."""

from __future__ import annotations

import subprocess
import sys

import pytest


@pytest.mark.parametrize("module", ["docforge.design", "docforge.callouts", "docforge.docsite.build"])
def test_module_imports_in_a_fresh_interpreter(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-c", f"import {module}"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_builtin_tokens_is_diagramforge_packaged_file() -> None:
    from diagramforge.host import packaged_tokens_path

    from docforge.design import BUILTIN_TOKENS

    assert BUILTIN_TOKENS.resolve() == packaged_tokens_path("builtin.json").resolve()
    assert BUILTIN_TOKENS.is_file()
