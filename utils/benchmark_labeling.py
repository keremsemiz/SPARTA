from _src_bootstrap import bootstrap_src_path

bootstrap_src_path()

import importlib
import sys

_MODULE = importlib.import_module("sparta.utils.benchmark_labeling")
sys.modules[__name__] = _MODULE
