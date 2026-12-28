#!/bin/bash
# encode.sh 9x16|4x5 out.mp4   joins the parts, smooths the gradients in 10 bits, converts to BT.709, light grain, soundtrack
# frames 0-1542 (final/m0..m3) are the same in both versions; the end card, frames 1543-1799, has its own two parts per version
set -e; cd "$(dirname "$0")"; K=$1; O=$2; [ -e "$O" ] && { echo "$O exists"; exit 1; }
F="scale=in_color_matrix=bt601:in_range=limited:out_range=full:flags=accurate_rnd+full_chroma_int,format=gbrp10,deband=1thr=0.012:2thr=0.012:3thr=0.012:4thr=0.012:range=28:blur=1,scale=in_range=full:out_color_matrix=bt709:out_range=limited:flags=accurate_rnd+full_chroma_int:sws_dither=ed,format=yuv420p,noise=alls=2:allf=t"
[ "$K" = 4x5 ] && F="crop=1080:1350:0:210,$F"
for i in 0 1 2 3; do echo "file 'm$i.mp4'"; done > final/m_$K.txt
ffmpeg -loglevel error -f concat -safe 0 -i final/m_$K.txt -i sound/master.wav -i final/end_${K}_0.mp4 -i final/end_${K}_1.mp4 \
  -filter_complex "[0:v]trim=end_frame=1543,setpts=PTS-STARTPTS[a];[2:v]setpts=PTS-STARTPTS[b];[3:v]setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0,$F[v]" -map "[v]" -map 1:a -r 60 \
  -c:v libx264 -preset medium -crf 18 -profile:v high -level 4.2 -g 120 -maxrate 18M -bufsize 27M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -ar 48000 -map_metadata -1 -metadata title="Paycheck vs the Month" -movflags +faststart "$O"
ls -la "$O" | awk '{print $5,$9}'
