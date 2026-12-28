#!/bin/bash
# encode.sh 9x16|4x5 out.mp4   joins the rendered parts (out/parts.txt), smooths gradients in 10 bits, adds a breath of grain and the soundtrack
set -e; cd "$(dirname "$0")"; K=$1; O=$2; [ -e "$O" ] && { echo "$O exists"; exit 1; }
F="format=yuv444p10le,deband=1thr=0.008:2thr=0.008:3thr=0.008:range=22:blur=1,scale=flags=accurate_rnd+full_chroma_int:sws_dither=ed,format=yuv420p,noise=alls=2:allf=t"
[ "$K" = 4x5 ] && F="crop=1080:1350:0:210,$F"
ffmpeg -loglevel error -f concat -safe 0 -i out/parts.txt -i out/snd/mix.wav -filter_complex "[0:v]$F[v]" -map "[v]" -map 1:a -r 30 -t 32 \
  -c:v libx264 -preset medium -crf 17 -profile:v high -level 4.2 -g 60 -maxrate 18M -bufsize 27M -x264-params aq-mode=3 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -ar 48000 -map_metadata -1 -metadata title="Restock my month" -movflags +faststart "$O"
ls -la "$O" | awk '{print $5,$9}'
