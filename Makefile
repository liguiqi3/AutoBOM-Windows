PYTHON ?= python3

.PHONY: test build-wheel-check run build-windows version-sync key-check

test:
	$(PYTHON) -m pytest -q

run:
	$(PYTHON) -m autobom_windows.cli --db ./.autobom/autobom-local.db materials-list

key-check:
	$(PYTHON) scripts/install_key_check.py

build-windows:
	$(PYTHON) scripts/build_windows_bundle.py

version-sync:
	node scripts/sync-version.cjs $(VERSION)
