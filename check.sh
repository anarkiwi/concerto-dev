#!/bin/sh
# Every check that a change has to pass.
set -eu
clang-format --style=LLVM --dry-run --Werror roms/*.c roms/maria.h roms/screen.h
black --check .
pylint concerto_dev concerto_patch.py tests
pysayme check concerto_dev concerto_patch.py --behaviour --dist numpy jennings capstone tqdm
python3 -m pytest -n auto --dist=worksteal --cov --cov-report=term-missing --cov-fail-under=86
