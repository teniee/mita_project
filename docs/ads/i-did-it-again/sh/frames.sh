#!/bin/bash
# frames.sh take [w h]   the pictures of a take, one file per frame, in the size of the film: calmer skin (CUBE=table, or none), a little crisper, a trace of sensor noise
set -e; cd "$(dirname "$0")/.."; T=$1; W=${2:-1080}; H=${3:-1920}; C=${CUBE:-script/skin.cube}; mkdir -p frames/$T; L="lut3d=file=$C:interp=tetrahedral,"; [ "$C" = none ] && L=
ffmpeg -n -loglevel error -i takes/$T.mp4 -map 0:v:0 -fps_mode passthrough -vf "${L}scale=$W:$H:force_original_aspect_ratio=increase:flags=lanczos,crop=$W:$H,unsharp=5:5:0.55:5:5:0,noise=c0s=5:c0f=t" -q:v 2 frames/$T/%05d.jpg
ls frames/$T | wc -l; ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate,nb_frames,width,height -of csv=p=0 takes/$T.mp4
