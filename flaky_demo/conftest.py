"""Controlled test-order shuffling for the flaky-test demonstration (Phase C).

This conftest only applies to files under flaky_demo/. The real suite in tests/ never
loads it, and CI does not either (pytest.ini: testpaths = tests).

If the environment variable FLAKY_DEMO_SEED is set, the collected tests are shuffled
with random.Random(seed). Every order can then be reproduced exactly by running again
with the same seed. The order actually used is printed in the report header line
"flaky-demo order". Without the variable, tests run in file order (pytest's default).

The shuffle is done here, not with a plugin such as pytest-randomly, so that no package
outside requirements.txt is needed.
"""
import os
import random

SEED_VARIABLE = "FLAKY_DEMO_SEED"


def pytest_collection_modifyitems(session, config, items):
    seed = os.environ.get(SEED_VARIABLE)
    if seed is None:
        order_note = "file order (no seed)"
    else:
        random.Random(int(seed)).shuffle(items)
        order_note = f"shuffled with seed {seed}"
    names = ", ".join(item.name for item in items)
    reporter = config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line(f"flaky-demo order ({order_note}): {names}")
