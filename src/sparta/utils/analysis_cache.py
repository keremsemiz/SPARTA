from collections import OrderedDict
from threading import RLock


class AnalysisCache:
    def __init__(self, maxsize=64):
        self.maxsize = maxsize
        self._entries = OrderedDict()
        self._lock = RLock()

    def get(self, key):
        with self._lock:
            value = self._entries.get(key)
            if value is None:
                return None
            self._entries.move_to_end(key)
            return value

    def set(self, key, value):
        with self._lock:
            self._entries[key] = value
            self._entries.move_to_end(key)
            while len(self._entries) > self.maxsize:
                self._entries.popitem(last=False)
            return value

    def clear(self):
        with self._lock:
            self._entries.clear()

    def __len__(self):
        with self._lock:
            return len(self._entries)


ANALYSIS_CACHE = AnalysisCache(maxsize=64)


def get_cached_analysis(cache_key):
    return ANALYSIS_CACHE.get(cache_key)


def set_cached_analysis(cache_key, result):
    return ANALYSIS_CACHE.set(cache_key, result)


def clear_analysis_cache():
    ANALYSIS_CACHE.clear()
