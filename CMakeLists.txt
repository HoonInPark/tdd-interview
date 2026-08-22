cmake_minimum_required(VERSION 3.16)
project(tdd-interview LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(CMAKE_LIB_TARGET_NAME "tdd-interview")
set(CMAKE_APP_TARGET_NAME "${CMAKE_LIB_TARGET_NAME}-bin")

# Do not put main or executable composition-only sources into the library.
set(PROJECT_LIB_SOURCES
  src/stdio-console.cpp
  src/scripted-tdd-interviewer.cpp
  src/file-brief-sink.cpp
  src/brief-renderer.cpp
)

add_library(
  ${CMAKE_LIB_TARGET_NAME} SHARED
  ${PROJECT_LIB_SOURCES}
)

add_library(
  plaif::${CMAKE_LIB_TARGET_NAME} ALIAS ${CMAKE_LIB_TARGET_NAME}
)

target_include_directories(
  ${CMAKE_LIB_TARGET_NAME}
  PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/src
)

# Build an executable only for projects that need a standalone process entry,
# using main plus the minimum composition-root sources.
set(PROJECT_APP_SOURCES
  src/main.cpp
  src/app.cpp
)

add_executable(
  ${CMAKE_APP_TARGET_NAME}
  ${PROJECT_APP_SOURCES}
)

target_link_libraries(
  ${CMAKE_APP_TARGET_NAME}
  PRIVATE
    ${CMAKE_LIB_TARGET_NAME}
)

set_target_properties(
  ${CMAKE_APP_TARGET_NAME} PROPERTIES
  OUTPUT_NAME ${CMAKE_LIB_TARGET_NAME}
)
