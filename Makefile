PYTHON ?= python3
NPM ?= npx

.PHONY: check lint types tailwind verify shot

check: lint types
	$(PYTHON) tools/check.py

lint:
	$(HOME)/.hermes/bin/uvx ruff@latest check --no-cache api tools

types:
	cd web && $(NPM) tsc --noEmit

tailwind:
	cd web && $(NPM) @tailwindcss/cli -i app/globals.css -o public/tw.css --minify

verify:
	$(PYTHON) tools/verify.py

shot:
	./scripts/shot.sh
