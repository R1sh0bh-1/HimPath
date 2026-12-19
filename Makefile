.PHONY: test lint api ui build deploy

test:
	.venv/bin/pytest -v

lint:
	.venv/bin/ruff check backend tests

api:
	.venv/bin/uvicorn local_server:app --app-dir backend --host 0.0.0.0 --port 8000 --reload

ui:
	cd frontend && npm run dev

build:
	cd frontend && npm run build

deploy:
	sam build && sam deploy --guided
