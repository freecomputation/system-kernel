.PHONY: check show verify map

PYTHON ?= python3
DEPOT ?= ../trinity/build/depot

check:
	$(PYTHON) -B -m unittest discover -v
	$(PYTHON) -B system-kernel show
	$(PYTHON) -B system-kernel show --json

show:
	$(PYTHON) -B system-kernel show

verify:
	$(PYTHON) -B system-kernel verify "$(DEPOT)" --packages

map:
	$(PYTHON) -B system-kernel map "$(DEPOT)"
