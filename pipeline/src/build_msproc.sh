#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
CXX=${CXX:-g++}
ZLIB_INCLUDE=${ZLIB_INCLUDE:-/home/easonwang/miniconda3/include}
"$CXX" -O3 -std=c++17 -fopenmp -I"$ZLIB_INCLUDE" -I. \
  msproc_full.cpp mzxml_parser.cpp centwave.cpp \
  -o ../../tools/msproc_full -Wl,-l:libz.so.1
