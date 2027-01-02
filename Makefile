.DEFAULT_GOAL := help
.PHONY: help try-demo try try-more try-friction demo holdout setup run test check check-live lint count build sessions install check-viewer film clean start serve tests test-all test-readers

start serve: sessions
tests: test

# The real interpreter, not a shim: a shim such as pyenv's writes to /dev/null, which the sandbox refuses.
# It is looked up once and handed on to each make below this one, since a shim looks for the version at every start.
PYTHON := $(or $(PYTHON),$(shell python3 -c 'import sys; print(sys.executable)'))
export PYTHON
export PYTHONPATH := src

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

CARGO := cargo build --release --locked -j 2 --manifest-path viewer/Cargo.toml
SESSIONS := viewer/target/release/sessions

build: ## build the viewer
	@$(CARGO)

sessions: build ## open the viewer on your sessions, for example make sessions ARGS="p:shop d:7"
	@$(SESSIONS) $(ARGS)

TRY := --home tmp/guide/home --index tmp/guide/index.db --no-ph

try-demo: ## write made-up sessions to tmp/guide, for GETTING-STARTED.md
	@$(PYTHON) -B docs/guide/demo.py

try: build ## open the viewer on the made-up sessions, or run a command on them, for example make try ARGS="usage"
	@$(SESSIONS) $(TRY) $(ARGS)

try-more: ## let the newest made-up session go on, while the viewer is open
	@$(PYTHON) -B docs/guide/demo.py more

# The cd is for the shell of this line only. In the project the agent sees what it would see in a real one.
try-friction: ## let Claude Code run the friction skill on the made-up project bakery; a few minutes, uses your plan
	@cd tmp/guide/bakery && claude --no-session-persistence -p "Follow $(CURDIR)/skills/friction/SKILL.md for the project $(CURDIR)/tmp/guide/bakery and the last 14 days, with --home $(CURDIR)/tmp/guide/home. OUT_FOLDER is $(CURDIR)/tmp/friction." --allowedTools "Read,Glob,Grep,Write,Bash(python3:*),Bash(ls:*),Bash(rm:*)"

install: build ## put the viewer into ~/.local/bin
	@mkdir -p $(HOME)/.local/bin && install -m 755 $(SESSIONS) $(HOME)/.local/bin/sessions && echo "sessions is in $(HOME)/.local/bin"

check-viewer: build ## drive the viewer on made-up sessions, all checks or ONLY="search words"
	@mkdir -p tmp && $(PYTHON) -B viewer/checks/check.py $(SESSIONS) $(ONLY)

setup: ## say which needed programs are missing; installs nothing
	@missing=0; for name in cargo python3 jq ccusage; do \
		if command -v $$name >/dev/null; then echo "$$name is there"; else echo "$$name is missing"; missing=1; fi; done; exit $$missing

run: ## start friction, version 1, without network or file writes, for example make run ARGS="calls --days 7"
	@sandbox-exec -f friction.sb $(PYTHON) -B -m friction $(ARGS)

demo: ## write two made-up weeks of sessions to tmp/demo, for WALKTHROUGH.md of version 1
	@$(PYTHON) -B docs/walkthrough/demo.py

test: ## run the checks on made-up and published sessions
	@$(PYTHON) -B tests/run.py

test-readers: ## run the tests in Rust: of the reader crate, on made-up files of Cursor, and of the viewer, which has none yet
	@cargo test --release --locked -j 2 --manifest-path viewer/Cargo.toml -p agent-data-readers --lib
	@out=$$(cargo test --release --locked -j 2 --manifest-path viewer/Cargo.toml --bins 2>&1); code=$$?; echo "$$out"; \
	[ $$code = 0 ] || exit $$code; echo "$$out" | grep -q "^test result: " || { echo "the tests of the viewer said nothing"; exit 1; }

# Every check that is there is in test-all, but for these:
# - make check-live reads the real sessions of whoever runs it and takes 10 minutes, so it is started by hand and on purpose.
# - make try-friction and the scores of holdout/keys need a model or a person to judge, and each set is scored once only.
# - The tests in tests/keys/*/repo, holdout/keys/*/repo and holdout/keys/blind5/start are data. Nothing there is run.
# - The spikes in .github/adrs are records of past work.
# - make lint is a target of its own, and make check runs both.
# The viewer comes last and alone, since its checks measure time.
JOBS ?= 4
part-%:
	@$(MAKE) --no-print-directory $* ONLY= >tmp/all/$*.log 2>&1; echo $$? >tmp/all/$*.exit

test-all: ## run every check that needs no real session and no model, and count them, at most JOBS=4 parts at once
	@rm -rf tmp/all && mkdir -p tmp/all
	@$(MAKE) --no-print-directory setup >tmp/all/setup.log || { grep missing tmp/all/setup.log; echo "test-all: nothing ran, since a program is missing"; exit 1; }
	@$(MAKE) --no-print-directory -j $(JOBS) part-test part-holdout part-test-readers
	@$(MAKE) --no-print-directory part-check-viewer
	@$(PYTHON) -B tests/total.py tmp/all test holdout test-readers check-viewer

check-live: ## compare with ccusage and jq on real sessions; prints equal or not
	@$(PYTHON) -B tests/live.py

# src and tests keep the rules of layout too (E4, E7). The other Python has several statements on a line on purpose.
# Not here: viewer/readers, a copy that is mended where it lives; the folders repo and start below keys, and .github/adrs, which are data and records.
# cargo fmt --check is left out: the viewer was never formatted by it, and doing so would rewrite each file.
lint: ## refuse what FORBIDDEN.md names, then ruff for the Python and clippy for the viewer, a warning is an error
	@$(PYTHON) -B tests/lint.py src
	@command -v ruff >/dev/null || { echo "make lint needs ruff, not found here"; exit 1; }
	@ruff check --quiet --isolated --no-cache --select E4,E7,E9,F src tests/*.py
	@ruff check --quiet --isolated --no-cache --select E9,F docs skills viewer/checks holdout/checks holdout/keys/blind5/*.py
	@cargo clippy --quiet --release --locked -j 2 --manifest-path viewer/Cargo.toml --all-targets -- -D warnings
	@echo "lint passed"

count: ## count commits that change the product, its checks and records
	@$(PYTHON) -B tests/count.py

holdout: ## run the holdout checks (not for builders), all or ONLY="test_..."
	@$(PYTHON) -B holdout/checks/run.py $(ONLY)

film: build try-demo ## draw the films of the README again, from the real program on made-up sessions
	@$(PYTHON) -B docs/film.py

check: lint test-all ## lint, then every check of test-all

clean: ## remove what make built and wrote. All else in tmp stays, such as the reports of the friction skill
	@rm -rf tmp/guide tmp/demo tmp/film tmp/all tmp/made-by-tests-* viewer/target
	@rmdir tmp 2>/dev/null || true
