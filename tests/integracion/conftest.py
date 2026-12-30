import sys
from pathlib import Path

DIRECTORIO = Path(__file__).resolve().parent
if str(DIRECTORIO) not in sys.path:
    sys.path.insert(0, str(DIRECTORIO))
