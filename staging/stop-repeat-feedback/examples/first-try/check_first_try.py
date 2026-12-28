"""python check_first_try.py quiz_v2   exits 0 if retries are never praised as a first try, 1 if they are."""
import importlib
import sys

Quiz = importlib.import_module(sys.argv[1]).Quiz
clean, retried = Quiz("l5"), Quiz("l5")
clean.try_line("l5")
for line in ("l2", "l3", "l5"):
    retried.try_line(line)
if clean.praise() != "right the first time" or retried.praise() == "right the first time":
    print(f"clean: {clean.praise()}; after two wrong lines: {retried.praise()}")
    sys.exit(1)
print("a retry is never praised as a first try")
