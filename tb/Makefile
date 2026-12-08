# Regression: one cocotb run per design (each has its own build dir and results file).
# Needs cocotb on PATH:  source ~/dft-venv/bin/activate
TOPS = counter alu ram16x8 core

.PHONY: all clean $(TOPS)
all: $(TOPS)

$(TOPS):
	$(MAKE) -f sim.mk TOP=$@

clean:
	rm -rf sim_build_* results_*.xml __pycache__
