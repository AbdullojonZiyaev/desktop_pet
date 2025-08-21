"""Runner script for the desktop pet.

This file now delegates to the modular implementation found in:
    - config.py          (tunable settings)
    - assets_loader.py   (loading sprites for states)
    - pet_widget.py      (PetWidget class with multi-state animation)

Usage:
    python idle_loop.py

Environment options:
    PET_SIZE / PET_SCALE   Scale sprite size
    PET_DEBUG=1            Verbose logging
"""

import sys
from PySide6 import QtWidgets
from pet_widget import PetWidget


def main():
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        pet = PetWidget()
        pet.show()
        return app.exec()



if __name__ == "__main__":  # pragma: no cover
        sys.exit(main())
