# PC build of firmware/core and its unit tests (FIRMWARE §16).
#   . .toolchain/env.sh
#   cmake -S firmware/host_test -B firmware/build/host -G Ninja -DCMAKE_C_COMPILER=clang
#   cmake --build firmware/build/host && ctest --test-dir firmware/build/host
# FIT files are read back with fitdecode when FIT_PYTHON points at a Python that has it.
cmake_minimum_required(VERSION 3.20)
project(openride_core C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
enable_testing()

set(FW ${CMAKE_CURRENT_SOURCE_DIR}/..)
file(GLOB CORE_SRC ${FW}/core/*.c ${FW}/core/proto/openride/link/*.pb.c)
add_library(openride_core STATIC ${CORE_SRC}
    ${FW}/third_party/nanopb/pb_common.c ${FW}/third_party/nanopb/pb_encode.c ${FW}/third_party/nanopb/pb_decode.c)
target_include_directories(openride_core PUBLIC ${FW}/core ${FW}/core/proto ${FW}/third_party/nanopb)
target_compile_options(openride_core PRIVATE -Wall -Wextra -Werror -Wno-unused-parameter)
if(NOT WIN32)
  target_link_libraries(openride_core PUBLIC m)
endif()

set(TESTS link frag txq xfer fit csv agents_md nav fusion coach recording geo rec nmea storage mirror sensor light key5 voice audio als brake event status cue ant radar sensors model wifi wifi_msg copro power selftest boot panel)
foreach(t ${TESTS})
  add_executable(test_${t} test_${t}.c)
  target_link_libraries(test_${t} openride_core)
  target_compile_options(test_${t} PRIVATE -Wall -Wextra -Wno-unused-parameter)
  add_test(NAME ${t} COMMAND test_${t} WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR})
endforeach()
target_sources(test_fusion PRIVATE tunnel_ride.c)   # synthetic tunnel rides, shared with the simulator

set(FIT_PYTHON "" CACHE FILEPATH "Python with fitdecode, for reading FIT files back")
if(FIT_PYTHON)
  add_test(NAME fit_readback COMMAND ${FIT_PYTHON} -I ${CMAKE_CURRENT_SOURCE_DIR}/fit_readback.py ${CMAKE_CURRENT_BINARY_DIR})
  set_tests_properties(fit PROPERTIES FIXTURES_SETUP fit_files)
  set_tests_properties(fit_readback PROPERTIES FIXTURES_REQUIRED fit_files)
endif()

# core/light_table.{c,h} are generated from docs/design/light-animations.json: fail while they are stale.
if(FIT_PYTHON)
  add_test(NAME light_table COMMAND ${FIT_PYTHON} -I ${FW}/tools/gen_light.py --check)
endif()
