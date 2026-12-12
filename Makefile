SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
FOLD ?= 4
DIR := build/f$(FOLD)
HLS_INC ?= $(shell dirname $$(dirname $$(command -v vitis-run)))/include
.PHONY: all check model internal hardware stalls evidence
all: check
check: evidence
model:
	mkdir -p build results
	python -m unittest discover -s tests -v
	python -m model.vectors
	python -m model.array_eval | tee results/array.txt
	python -m model.cases build/cases.txt
internal: model
	python -m model.internal build/internal.txt
	g++ -std=c++17 -I$(HLS_INC) hls/internal_tb.cpp -o build/internal
	cd build && ./internal > internal_results.txt
	cp build/internal_results.txt results/internal.txt
hardware: internal
	test "$(FOLD)" = 4 || test "$(FOLD)" = 2
	mkdir -p $(DIR)
	cp build/cases.txt $(DIR)/
	cd $(DIR) && FOLD=$(FOLD) vitis-run --mode hls --tcl ../../hls/run.tcl 2>&1 | tee run.txt
stalls: hardware
	cd $(DIR) && bash ../../hls/stalls.sh 2>&1 | tee stalls.txt
evidence: stalls
	python hls/collect.py $(FOLD)
	python hls/compare.py $(FOLD)
