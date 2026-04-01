import os
import tempfile


mpl_dir = os.path.join(tempfile.gettempdir(), "sparta-mpl")
os.makedirs(mpl_dir, exist_ok=True)
os.environ["MPLCONFIGDIR"] = mpl_dir
os.environ.setdefault("XONSH_HISTORY_BACKEND", "dummy")
