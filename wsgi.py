from _src_bootstrap import bootstrap_src_path

bootstrap_src_path()

from sparta.app import server  # noqa: E402
import os


if __name__ == "__main__":
    server.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8050)), debug=False)
