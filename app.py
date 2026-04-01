from _src_bootstrap import bootstrap_src_path

bootstrap_src_path()

from sparta.app import app, main, server  # noqa: E402,F401


if __name__ == "__main__":
    main()
