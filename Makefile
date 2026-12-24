.DEFAULT_GOAL := help
.PHONY: help holdout

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

holdout: ## run the holdout checks (not for builders)
	@python3 -B holdout/checks/checks.py
