.PHONY: dev-up dev-status dev-logs dev-logs-follow dev-down db-upgrade test-integration test-s011 test-e2e check-compose test-lifecycle

ifeq ($(WITH_VALKEY),1)
DEV_OPTIONS := --with-valkey
endif

dev-up:
	python3 scripts/dev.py up $(DEV_OPTIONS)

dev-status:
	python3 scripts/dev.py status

dev-logs:
	python3 scripts/dev.py logs

dev-logs-follow:
	python3 scripts/dev.py logs --follow

dev-down:
	python3 scripts/dev.py down

db-upgrade:
	python3 scripts/dev.py db-upgrade

test-integration:
	python3 scripts/dev.py test-integration

test-s011:
	python3 scripts/dev.py test-s011

test-e2e:
	python3 scripts/dev.py test-e2e

check-compose:
	python3 scripts/check-compose-config.py

test-lifecycle:
	uv run --locked pytest tests/test_dev_lifecycle.py
