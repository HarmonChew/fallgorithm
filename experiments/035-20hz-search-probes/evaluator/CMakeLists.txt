cmake_minimum_required(VERSION 3.20)
project(fallgorithm_search_bench LANGUAGES CXX)

# The batched-evaluator study (../batched-evaluator.md). Not part of the library build:
#   cmake -S experiments/035-20hz-search-probes/evaluator -B .build/search-bench \
#         -DCMAKE_BUILD_TYPE=Release -DTORCH_ROOT=<site-packages>/torch \
#         -DBLOCK_STACK_ROOT=<block-stack checkout> [-DWITH_CUDA=ON]
#   cmake --build .build/search-bench --parallel
# The native sources compile with the library's flags (native/CMakeLists.txt), plus -g for
# the sampler's addr2line; net.cpp's net_forward is renamed so the bench can wrap it.

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(NATIVE "${CMAKE_CURRENT_SOURCE_DIR}/../../../native")
set(BLOCK_STACK_ROOT "${NATIVE}/../../block-stack" CACHE PATH "Block Stack checkout")
set(TORCH_ROOT "" CACHE PATH "the torch package directory (site-packages/torch)")
option(WITH_CUDA "link libtorch_cuda (for --device cuda)" OFF)
set(BLOCK_STACK_BUILD_APP OFF)
set(BLOCK_STACK_BUILD_PYTHON OFF)
set(BLOCK_STACK_BUILD_TESTS OFF)
add_subdirectory("${BLOCK_STACK_ROOT}" block-stack EXCLUDE_FROM_ALL)

add_executable(search_bench search_bench.cpp "${NATIVE}/net.cpp" "${NATIVE}/net_layer2.cpp")
target_link_libraries(search_bench PRIVATE blocks_core)
target_compile_options(search_bench PRIVATE -Wall -Wextra -fno-fast-math -ffp-contract=off -g)
target_compile_definitions(search_bench PRIVATE _GLIBCXX_USE_CXX11_ABI=1)
set_source_files_properties("${NATIVE}/net.cpp" PROPERTIES
    COMPILE_OPTIONS "-O3;-march=native;-ffp-contract=fast"
    COMPILE_DEFINITIONS "net_forward=net_forward_impl")
set_source_files_properties("${NATIVE}/net_layer2.cpp" PROPERTIES
    COMPILE_OPTIONS "-O3;-march=native;-ffp-contract=off")
target_include_directories(search_bench SYSTEM PRIVATE "${TORCH_ROOT}/include"
                           "${TORCH_ROOT}/include/torch/csrc/api/include")
target_link_directories(search_bench PRIVATE "${TORCH_ROOT}/lib")
set(TORCH_LIBS torch torch_cpu c10)
if(WITH_CUDA)
    list(APPEND TORCH_LIBS torch_cuda c10_cuda)
    target_link_options(search_bench PRIVATE "-Wl,--no-as-needed")
endif()
target_link_libraries(search_bench PRIVATE ${TORCH_LIBS} dl)
set_target_properties(search_bench PROPERTIES BUILD_RPATH "${TORCH_ROOT}/lib")
target_link_options(search_bench PRIVATE -no-pie)
set_property(TARGET search_bench PROPERTY POSITION_INDEPENDENT_CODE OFF)
