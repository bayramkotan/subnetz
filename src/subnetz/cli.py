"""`subnetz` opens the window; `subnetz <something>` works in the terminal."""
import locale
import os
import sys

from subnetz.engine import ask


def system_language():
    """The locale name; the engine finds the language in it."""
    name = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    if not name:
        try:
            name = locale.getlocale()[0] or ""
        except ValueError:
            pass
    return name


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args:
        from subnetz.app import run
        return run()
    answer = ask("cli", system_language(), args=args)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    print(answer["text"], file=sys.stderr if answer["code"] else sys.stdout)
    return answer["code"]
