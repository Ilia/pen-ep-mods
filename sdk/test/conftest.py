import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SDK = HERE.parent                      # the directory the modules are imported from (sdk/, or sdk/mutants/ under mutmut)
REPO = next(p for p in HERE.parents if (p / "tools/make.py").exists())      # the repository root, either way
sys.path[:0] = [str(SDK), str(HERE), str(REPO / "tools")]

TOOLCHAIN = (REPO / "build/toolchain/bin/mn10300-elf-gcc").exists()
STOCK = (REPO / "firmware/OLY_E_068_1402_0000_0000.BIN").exists()
needs_toolchain = pytest.mark.skipif(not TOOLCHAIN, reason="build/toolchain is not installed")
needs_stock = pytest.mark.skipif(not STOCK, reason="firmware/OLY_E_068_1402_0000_0000.BIN is not present")


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Each recipe built once per test session: {recipe name: (report, scratch dir)}."""
    import build
    cache = {}

    def get(recipe: str):
        if recipe not in cache:
            scratch = tmp_path_factory.mktemp(recipe)
            cache[recipe] = (build.build(SDK / "specs" / f"{recipe}.toml", scratch), scratch)
        return cache[recipe]
    return get
