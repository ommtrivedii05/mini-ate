#!/usr/bin/env bash
# Synthesize the counter to a gate-level JSON netlist (input for the week-5 fault simulator).
set -e
cd "$(dirname "$0")/.."
yosys -q -p "read_verilog rtl/counter.v; synth -top counter; stat; write_json docs/counter_netlist.json"
echo "Wrote docs/counter_netlist.json"
