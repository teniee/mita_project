#!/bin/bash
# encode.sh name 9x16|4x5 mix.wav out.mp4   joins the parts of render.sh and adds the sound
set -e; cd "$(dirname "$0")"; N=$1; K=$2; M=$3; O=$4; [ -e "$O" ] && { echo "$O exists"; exit 1; }
F="scale=flags=accurate_rnd+full_chroma_int:sws_dither=ed,format=yuv420p"; [ "$K" = 4x5 ] && F="crop=1080:1350:0:210,$F"; FPS=$(python3 -I -c "import json; print(json.load(open('out/timeline.json'))['fps'])")
ffmpeg -loglevel error -f concat -safe 0 -i out/$N/parts.txt -i "$M" -filter_complex "[0:v]$F[v]" -map "[v]" -map 1:a -r $FPS -shortest \
  -c:v libx264 -preset medium -crf 19 -profile:v high -level 4.2 -g $((FPS * 2)) -maxrate 18M -bufsize 27M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -ar 48000 -map_metadata -1 -metadata title="I did it again" -metadata comment="The woman in this video, her voice and the places she is in are AI-generated." -movflags +faststart "$O"
ls -la "$O" | awk '{print $5,$9}'
