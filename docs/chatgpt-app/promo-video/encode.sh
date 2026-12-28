#!/bin/bash
# encode.sh <final folder> <main|launch> <out.mp4>: joins the parts, smooths the gradients in 10 bits, converts the colours to BT.709, adds a light grain and the soundtrack
set -e
D=$1; L=$2; O=$3; [ -e "$O" ] && { echo "$O exists"; exit 1; }
F="scale=in_color_matrix=bt601:in_range=limited:out_range=full:flags=accurate_rnd+full_chroma_int,format=gbrp10,deband=1thr=0.012:2thr=0.012:3thr=0.012:4thr=0.012:range=28:blur=1,scale=in_range=full:out_color_matrix=bt709:out_range=limited:flags=accurate_rnd+full_chroma_int:sws_dither=ed,format=yuv420p,noise=alls=3:allf=t"
ffmpeg -loglevel error -f concat -safe 0 -i "$D/$L.txt" -i "$(dirname "$0")/audio/master.wav" -map 0:v -map 1:a -vf "$F" -r 60 \
  -c:v libx264 -preset medium -crf 17 -profile:v high -level 4.2 -g 120 -maxrate 20M -bufsize 30M -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 256k -ar 48000 -metadata title="MITA in ChatGPT" -movflags +faststart "$O"
ls -la "$O"
