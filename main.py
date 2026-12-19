"""PyInstaller / source entry: ``python main.py`` or ``python -m bark_bark``."""
from bark_bark.app import main

if __name__ == "__main__":
    raise SystemExit(main())