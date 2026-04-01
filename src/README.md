# Source Tree

The canonical SPARTA application source code is stored under [`src/sparta`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta).

Top-level modules such as [`app.py`](/Users/keremsemiz/Downloads/SPARTA-Release/app.py) and [`callbacks.py`](/Users/keremsemiz/Downloads/SPARTA-Release/callbacks.py) are compatibility shims that forward imports to the package under `src/`.

This layout exists to satisfy SoftwareX guidance that the source code should be present under `repo/src`.
