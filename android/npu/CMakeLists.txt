# whisper-cli con el motor Hexagon (NPU de Snapdragon) + un comprobador que dice si la NPU del celular responde.
cmake_minimum_required(VERSION 3.22)
project(ytl_npu C CXX)
add_subdirectory(${WHISPER_DIR} whisper)
add_executable(npu-probe probe.cpp)
target_link_libraries(npu-probe PRIVATE ggml)
