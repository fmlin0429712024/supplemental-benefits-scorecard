export DATA_ROOT ?= ./data
export PYTHONPATH := pipeline/src

synth:   ; python3 -m scorecard.synth synthetic-2026-W48
run:     ; python3 -m scorecard.worker.runner
gate:    ; python3 -m scorecard.gate --run
test:    ; cd pipeline && python3 -m pytest -q
web:     ; cd web && npx next dev
all: synth gate
