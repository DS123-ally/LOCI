import sys


if sys.version_info >= (3, 14):
    raise RuntimeError(
        "Loci backend requires Python 3.11, 3.12, or 3.13. "
        "Python 3.14 is not compatible with the current LangGraph/LangChain "
        "Pydantic v1 dependency path. Recreate backend/.venv with Python 3.11 "
        "or earlier, then reinstall requirements."
    )
