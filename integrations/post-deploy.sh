#!/bin/sh
# Tell Went Live a deploy finished. Put this as the last step of your pipeline.
# Usage: post-deploy.sh O123 123456789012 my-stack us-east-2 "$BUILD_ID"
set -eu
wentlive notify --opportunity "$1" --account "$2" --stack "$3" --region "$4" --run-id "${5:-}"
