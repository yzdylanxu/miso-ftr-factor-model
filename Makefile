PYTHON ?= .venv/bin/python
export MPLCONFIGDIR := $(CURDIR)/work/mpl

.PHONY: check
check:
	"$(PYTHON)" -m unittest discover -s tests -v
	"$(PYTHON)" -m report.Submission.verify
