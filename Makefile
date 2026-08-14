.PHONY: help distribution consistent hotkey all

# Pure standard library — no dependencies, no services, nothing to install.
PY ?= python3

help:
	@echo "make distribution - hash vs key-range: load balance, hot spots, range-query cost"
	@echo "make consistent   - virtual nodes fix key skew; a hot key still skews load"
	@echo "make hotkey       - one celebrity key melts a shard; random-suffix split spreads it"
	@echo "make all          - run all three"

distribution:
	$(PY) sim/distribution.py

consistent:
	$(PY) sim/consistent_hashing.py

hotkey:
	$(PY) sim/hot_key.py

all: distribution consistent hotkey
