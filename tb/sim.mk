# Per-design cocotb run. Invoked by the Makefile as: make -f sim.mk TOP=<design>
SIM ?= icarus
TOPLEVEL_LANG = verilog

SRC_counter = counter.v
SRC_alu     = alu.v
SRC_ram16x8 = ram16x8.v
SRC_core    = alu.v ram16x8.v core.v

VERILOG_SOURCES = $(addprefix $(CURDIR)/../rtl/,$(SRC_$(TOP)))
COCOTB_TOPLEVEL = $(TOP)
TESTS_core = test_core,test_scan
COCOTB_TEST_MODULES = $(or $(TESTS_$(TOP)),test_$(TOP))
SIM_BUILD = sim_build_$(TOP)
COCOTB_RESULTS_FILE = results_$(TOP).xml

include $(shell cocotb-config --makefiles)/Makefile.sim
