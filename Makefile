.PHONY: check show verify map

PYTHON ?= python3
DEPOT ?= ../trinity/build/depot

check:
	$(PYTHON) -B -m unittest discover -v
	$(PYTHON) -B king.py show

show:
	$(PYTHON) -B king.py show

verify:
	$(PYTHON) -B king.py verify "$(DEPOT)" --packages

map:
	$(PYTHON) -B king.py map "$(DEPOT)"
