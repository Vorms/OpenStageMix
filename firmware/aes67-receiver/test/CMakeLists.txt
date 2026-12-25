# Tests sur PC, sans ESP32 :
#   cmake -S test -B build && cmake --build build --config Debug
#   ctest --test-dir build -C Debug --output-on-failure
cmake_minimum_required(VERSION 3.16)
project(aes67_receiver_tests CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(MSVC)
    add_compile_options(/W4 /utf-8)
else()
    add_compile_options(-Wall -Wextra)
endif()

# Les classes sans appel ESP32, compilées telles quelles.
set(SRC ${CMAKE_CURRENT_SOURCE_DIR}/../src)
find_package(Threads REQUIRED)
add_library(receiver_core STATIC
    ${SRC}/jitter_buffer.cpp ${SRC}/level_meter.cpp ${SRC}/monitor.cpp
    ${SRC}/playout_engine.cpp ${SRC}/rtp_packet.cpp ${SRC}/rtp_session.cpp)
target_include_directories(receiver_core PUBLIC ${SRC})
target_link_libraries(receiver_core PUBLIC Threads::Threads)

add_executable(test_receiver test_receiver.cpp)
target_link_libraries(test_receiver receiver_core)
enable_testing()
add_test(NAME receiver COMMAND test_receiver)

# Récepteur complet sur PC, à essayer avec le vrai simulateur (sockets Linux).
if(UNIX)
    add_executable(pc_receiver pc_receiver.cpp)
    target_link_libraries(pc_receiver receiver_core)
endif()
