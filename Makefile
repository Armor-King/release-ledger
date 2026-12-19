.PHONY: check test package
test:
	python -m unittest -v
check: test
	ruff check --exclude build --select F,I .
	ruff format --exclude build --check .
	mypy --ignore-missing-imports --follow-imports=skip api.py gate.py ledger.py evidence.py
package:
	python -m build --wheel
