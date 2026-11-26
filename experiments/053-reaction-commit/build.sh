#!/bin/sh
# 053 free look: the scratch library (tracked native/ unchanged). Run from the project root.
set -e
rm -rf runs/053/native runs/053/build
cp -r native runs/053/native
# a value() call counter in the scratch netsearch.hpp
python3 - <<'PY'
p = "runs/053/native/netsearch.hpp"
s = open(p).read()
s = s.replace("constexpr double net_tetris_points", "inline std::uint64_t g_value_calls_053 = 0;\n\nconstexpr double net_tetris_points", 1)
old = "    double value(const Columns& columns, int lines, int drought, int last, int start_level) const {\n"
assert s.count(old) == 1
s = s.replace(old, old + "        ++g_value_calls_053;\n")
open(p, "w").write(s)
PY
cat experiments/053-reaction-commit/freelook.cpp >> runs/053/native/c_api.cpp
cmake -S runs/053/native -B runs/053/build -DCMAKE_BUILD_TYPE=Release \
    -DBLOCK_STACK_ROOT="$(realpath ../block-stack)" > /dev/null
cmake --build runs/053/build --target fallgorithm_native --parallel 8 2>&1 | grep -E "error|warning: unused|Built" || true
ls -la runs/053/build/libfallgorithm_native.so
