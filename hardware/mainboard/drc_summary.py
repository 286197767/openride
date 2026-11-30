"""Print DRC violation counts by type. Fail on anything except unrouted nets (no tracks yet) and
silkscreen cosmetics from library footprints (silk clipped by mask, silk touching silk)."""
import collections, re, sys

text = open(sys.argv[1], encoding="utf-8").read()
kinds = collections.Counter(re.findall(r"^\[(\w+)\]", text, re.M))
unconnected = int((re.search(r"Found (\d+) unconnected", text) or [0, 0])[1])
print("DRC:", dict(kinds), "unconnected pads:", unconnected)
sys.exit(1 if set(kinds) - {"unconnected_items", "silk_over_copper", "silk_overlap", "silk_edge_clearance"} else 0)
