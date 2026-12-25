.PHONY: setup tables test lint demo serve backup labels

setup:
	git config core.hooksPath tools/hooks

tables:
	@python3 tools/tables.py

test: tables
	@PYTHONPATH=src python3 -m unittest discover -s tests

lint:
	@python3 tools/lint.py

demo:
	@PYTHONPATH=src python3 tools/demo.py

serve:
	@PYTHONPATH=src python3 -m mossgate serve

backup:
	@PYTHONPATH=src python3 tools/backup.py

labels:
	@mkdir -p var
	@PYTHONPATH=src python3 tools/labels.py > var/labels.log 2>&1 &
	@echo "labels: started, see var/labels.log"
