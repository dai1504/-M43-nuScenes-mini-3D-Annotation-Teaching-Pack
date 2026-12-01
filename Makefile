.PHONY: install install-app test lint build validate app

install:
	python3 -m pip install -e '.[dev]'

install-app:
	python3 -m pip install -e '.[dev,app]'

test:
	python -m unittest discover -s tests -v

lint:
	python -m ruff check src tests

build:
	m43-pack build --config config/example.json

validate:
	m43-pack validate --pack-dir pack

app:
	python3 -m streamlit run streamlit_app.py

