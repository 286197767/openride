"""Print DRC violation counts by type. Fail on anything except unconnected items (only the key nets are routed)."""
import collections, re, sys

text = open(sys.argv[1], encoding="utf-8").read()
kinds = collections.Counter(re.findall(r"^\[(\w+)\]", text, re.M))
unconnected = int((re.search(r"Found (\d+) unconnected", text) or [0, 0])[1])
print("DRC:", dict(kinds), "unconnected pads:", unconnected)
complete = re.search(r"Found \d+ DRC violations", text)  # a truncated report proves nothing
sys.exit(1 if set(kinds) - {"unconnected_items"} or not complete else 0)
