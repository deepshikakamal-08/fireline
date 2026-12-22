"""Every script imports this package, so this is the one place for a Windows fix:
without it, printing "✔" fails when the output goes to a file instead of the screen."""
import sys

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")
