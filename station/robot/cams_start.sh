#!/bin/bash
# Runs ON THE ROBOT (sent by scripts/cameras.sh). (Re)starts both camera streamers in the background.
# The kill patterns use [x] brackets so they never match this script's own command line.
D=${CAMDIR:-$HOME}
pkill -f "[u]sbcam_server.py"; pkill -f "[f]fmpeg.*image2pipe"; sleep 1
if [ -n "$CAM_TEST" ]; then            # test mode: synthetic pictures, no cameras (used by the local self-test)
  nohup python3 $D/usbcam_server.py --test --port 8099 --fps 8 > $D/cam_top.log 2>&1 < /dev/null &
  nohup python3 $D/usbcam_server.py --test --port 8100 --fps 8 > $D/cam_wrist.log 2>&1 < /dev/null &
else
  nohup python3 $D/usbcam_server.py --name "HD 720P" --port 8099 --fps 8 > $D/cam_top.log 2>&1 < /dev/null &
  nohup python3 $D/usbcam_server.py --name "H264 USB Camera" --port 8100 --fps 8 --reencode > $D/cam_wrist.log 2>&1 < /dev/null &
fi
sleep 4
echo "--- top:";   tail -n 3 $D/cam_top.log
echo "--- wrist:"; tail -n 3 $D/cam_wrist.log
