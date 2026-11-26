#!/bin/sh
# Run from the project root. The offline evaluator lives in a scratch library.
set -eu
mkdir -p runs/054b/native
cp native/* runs/054b/native/
.venv/bin/python - <<'PY'
from pathlib import Path

path = Path("runs/054b/native/netsearch.hpp")
source = path.read_text()
marker = "constexpr double net_tetris_points"
signature = "int start_level) const {\n        const double v = net_value"
assert source.count(marker) == source.count(signature) == 1
source = source.replace(marker, "inline thread_local std::uint64_t value_calls_054b = 0;\n\n" + marker)
source = source.replace(signature, signature.replace("        const double",
                        "        ++value_calls_054b;\n        const double"))
path.write_text(source)
PY
{
    printf '\n#include <numeric>\n#include <stdexcept>\n'
    cat experiments/054-selective-search/freelook.cpp
} >> runs/054b/native/c_api.cpp
cmake -S runs/054b/native -B runs/054b/build -DCMAKE_BUILD_TYPE=Release \
    -DBLOCK_STACK_ROOT="$(realpath "${BLOCK_STACK_ROOT:-../block-stack}")"
cmake --build runs/054b/build --target fallgorithm_native --parallel 8
