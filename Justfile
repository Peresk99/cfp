dev:
    uv run python manage.py runserver

test:
    uv run pytest

test-v:
    uv run pytest -v

lint:
    uv run ruff check .

format:
    uv run ruff format .

types:
    uv run mypy .

check:
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest

migrate:
    uv run python manage.py migrate

makemigrations:
    uv run python manage.py makemigrations
