.PHONY: install migrate api worker web test schemas demo

install:
	pip install -r requirements/lock.txt && pip install -e . --no-deps
migrate:
	genesis-x db upgrade
api:
	genesis-x serve --reload
worker:
	genesis-x worker
web:
	cd apps/web && npm run dev
test:
	pytest
schemas:
	genesis-x schemas export
demo:
	python scripts/demo_synthetic.py
