# path: Makefile
VENV=.venv
PY=$(VENV)/bin/python
PIP=$(VENV)/bin/pip

.PHONY: venv install run clean

venv:
	@test -d $(VENV) || python3 -m venv $(VENV)
	@echo "👉 Aktivieren: source $(VENV)/bin/activate"

install: venv
	@$(PY) -m pip install --upgrade pip
	@$(PIP) install -r requirements.txt
	@echo "✅ Dependencies installiert"

run:
	@$(PY) totp_gui.py

clean:
	@rm -rf __pycache__ .pytest_cache
