#!/bin/sh
# Tell Went Live a deploy finished, wait for the stack to be live, and write the proof. Put this as the last step of your pipeline.
# The step waits up to 30 minutes for the stack (wentlive watch-stack --max-seconds changes that).
# Usage: post-deploy.sh O123 123456789012 my-stack us-east-2 "$BUILD_ID"
set -eu
launch_id=$(wentlive notify --opportunity "$1" --account "$2" --stack "$3" --region "$4" --run-id "${5:-}")
wentlive watch-stack "$launch_id"
wentlive evidence "$launch_id"
