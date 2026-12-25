"""The Rust engine, seen from Python. Every calculation and every lesson text comes from there."""
import json

from subnetz import _engine


class EngineError(ValueError):
    def __init__(self, error):
        super().__init__(error["message"])
        self.code = error["code"]


def ask(op, lang="en", **fields):
    answer = json.loads(_engine.call(json.dumps({"op": op, "lang": lang, **fields})))
    if isinstance(answer, dict) and isinstance(answer.get("error"), dict):
        raise EngineError(answer["error"])
    return answer


def dotted(value):
    return ".".join(str(value >> s & 255) for s in (24, 16, 8, 0))
