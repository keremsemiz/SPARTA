# Source Tree

The canonical SPARTA application source code is stored under
[`src/sparta`](sparta).

Top-level files such as [`../app.py`](../app.py) and
[`../callbacks.py`](../callbacks.py) are compatibility shims that forward to the
package under `src/`.

This layout is intentional and keeps the repository aligned with SoftwareX
expectations that source code be present under `repo/src`.
