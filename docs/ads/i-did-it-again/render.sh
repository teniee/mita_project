#!/bin/bash
# render.sh name   draws all frames in four parallel parts -> out/<name>/p0..p3.mkv and parts.txt
set -e; cd "$(dirname "$0")"; N=$1; mkdir -p out/$N; export NODE_PATH=$(npm root -g); T=$(python3 -I -c "import json; print(json.load(open('out/timeline.json'))['frames'])"); : > out/$N/parts.txt
for k in 0 1 2 3; do a=$((T * k / 4)); z=$((T * (k + 1) / 4)); echo "file 'p$k.mkv'" >> out/$N/parts.txt; node film/render.js out/$N/p$k.mkv $a $z & done; wait; echo "all $T frames"
