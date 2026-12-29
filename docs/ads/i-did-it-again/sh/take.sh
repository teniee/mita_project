#!/bin/bash
# take.sh name film.mkv   a finished scene of the model becomes a take of the film
set -e; cd "$(dirname "$0")/.."; ffmpeg -n -v error -i "$2" -c:v libx264 -crf 8 -preset fast -pix_fmt yuv420p -vf "scale=out_color_matrix=bt709" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a pcm_f32le -f mov takes/$1.mp4; sh/frames.sh $1
