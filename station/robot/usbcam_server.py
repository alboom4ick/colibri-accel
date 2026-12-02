#!/usr/bin/env python3
"""MJPEG streamer for a USB camera plugged into the Ned2. Runs ON THE ROBOT (Python 3.8, standard library + ffmpeg only).

  python3 usbcam_server.py --name "HD 720P" --port 8099            # find the camera by name, serve it
  python3 usbcam_server.py --device /dev/video5 --size 640x480     # or give the device
  python3 usbcam_server.py --test                                  # synthetic test pattern (no camera, for checking the client)

  http://<robot>:8099/stream       multipart MJPEG (what the recorder app reads)
  http://<robot>:8099/snapshot.jpg one frame
  http://<robot>:8099/status       JSON: frames, fps, camera, last ffmpeg error

The camera's own JPEG frames are passed through (ffmpeg -c copy): no decoding or re-encoding on the Pi. If the camera has no
MJPEG mode at the chosen size, ffmpeg's error is kept in /status; try another --size or add --reencode (uses more CPU).
It never touches the Niryo software; Ctrl-C stops it.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOI, EOI = b"\xff\xd8", b"\xff\xd9"


def find_devices(name):
    """All /dev/videoN whose V4L2 name contains `name`, lowest first. A UVC camera exposes several nodes (capture, H.264,
    metadata) and their numbers change when cameras are re-plugged or the robot reboots, so the caller probes them."""
    out = []
    paths = glob.glob("/sys/class/video4linux/video*")
    for path in sorted(paths, key=lambda p: int(p.rsplit("video", 1)[1])):
        try:
            cam = open(path + "/name").read().strip()
        except OSError:
            continue
        if name.lower() in cam.lower():
            out.append(("/dev/" + os.path.basename(path), cam))
    if not out:
        raise SystemExit("no camera matching %r in /sys/class/video4linux" % name)
    return out


class Hub:
    def __init__(self):
        self.cv = threading.Condition()
        self.frame, self.n, self.t0, self.err, self.cam = None, 0, time.time(), "", ""
        self.tried = {}               # device -> last error line, so a wrong node can be diagnosed from /status
        self.send_fps = 10.0           # per-client rate limit: the camera makes ~30 fps, the Wi-Fi link cannot carry that

    def put(self, jpg):
        with self.cv:
            self.frame, self.n = jpg, self.n + 1
            self.cv.notify_all()

    def wait_new(self, last_n, timeout=5.0):
        with self.cv:
            self.cv.wait_for(lambda: self.n != last_n, timeout)
            return self.frame, self.n


FFMPEG = os.environ.get("USBCAM_FFMPEG", "ffmpeg")


def capture_loop(hub, args):
    cands = list(args.candidates) or [None]
    k = 0
    while True:
        dev = cands[k % len(cands)]
        if args.test:
            cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                   "testsrc=size=%s:rate=30" % args.size, "-c:v", "mjpeg", "-q:v", "5", "-f", "image2pipe", "-"]
        else:
            # --reencode: decode (e.g. an H.264-only device) and encode JPEG, but only the frames that are sent (-r): cheap enough on the Pi
            codec = (["-r", str(args.fps), "-c:v", "mjpeg", "-q:v", "5"] if args.reencode else ["-c:v", "copy"])
            # --reencode reads e.g. the camera's H.264 device: tell ffmpeg not to buffer/probe it (saves a few hundred ms)
            fmt = (["-fflags", "nobuffer", "-flags", "low_delay", "-probesize", "32", "-analyzeduration", "0"]
                   if args.reencode else ["-input_format", "mjpeg"])
            cmd = ([FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "v4l2"] + fmt +
                   ["-video_size", args.size, "-framerate", str(args.fps), "-i", dev] + codec + ["-f", "image2pipe", "-"])
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        err = []
        def read_err(proc=proc, err=err, dev=dev):
            msg = proc.stderr.read().decode(errors="replace")[-400:]
            err.append(msg); hub.err = msg
            if dev:
                hub.tried[dev] = msg.strip().splitlines()[-1] if msg.strip() else "ended"
        threading.Thread(target=read_err, daemon=True).start()
        produced, buf = 0, b""
        while True:
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            buf += chunk
            while True:
                a = buf.find(SOI)
                if a < 0:
                    buf = b""
                    break
                b = buf.find(EOI, a + 2)
                if b < 0:
                    buf = buf[a:]
                    break
                if produced == 0 and dev:
                    hub.cam = "%s (%s)" % (dev, hub.cam.split(" (")[0]); hub.err = ""; hub.tried[dev] = "ok"
                produced += 1
                hub.put(buf[a:b + 2])
                buf = buf[b + 2:]
        proc.wait()
        if produced == 0:
            k += 1                 # this node gave nothing (busy / metadata / wrong): try the next one right away
            time.sleep(0.3 if len(cands) > 1 and k % len(cands) else 2.0)
        else:
            time.sleep(2.0)        # it worked and then stopped (unplugged?): retry the same node


def make_handler(hub):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/stream"):
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                n, last = -1, 0.0
                try:
                    while True:
                        jpg, n2 = hub.wait_new(n)
                        if jpg is None or n2 == n:
                            continue
                        n = n2
                        if time.time() - last < 1.0 / hub.send_fps:      # drop frames, always send the newest one
                            continue
                        last = time.time()
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg))
                        self.wfile.write(jpg + b"\r\n")
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
            elif self.path.startswith("/snapshot"):
                jpg, _ = hub.wait_new(-1)
                self.send_response(200 if jpg else 503)
                self.send_header("Content-Type", "image/jpeg")
                self.end_headers()
                self.wfile.write(jpg or b"")
            elif self.path.startswith("/status"):
                dt = max(time.time() - hub.t0, 1e-6)
                body = json.dumps({"camera": hub.cam, "frames": hub.n, "camera_fps": round(hub.n / dt, 1), "send_fps": hub.send_fps, "error": hub.err, "tried": hub.tried}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_error(404)
    return H


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", default="HD 720P", help="V4L2 camera name to look for (default: the second camera, 'HD 720P')")
    p.add_argument("--device", help="explicit device, or a comma list to probe, e.g. /dev/video5 (overrides --name)")
    p.add_argument("--size", default="640x480")
    p.add_argument("--fps", type=int, default=10, help="frames per second SENT to each client (the camera itself runs ~30)")
    p.add_argument("--port", type=int, default=8099)
    p.add_argument("--reencode", action="store_true", help="decode and re-encode instead of passing the camera's JPEG through")
    p.add_argument("--test", action="store_true", help="synthetic test pattern instead of a camera")
    args = p.parse_args()
    hub = Hub()
    hub.send_fps = args.fps
    args.candidates = []
    if args.test:
        hub.cam = "test pattern"
    else:
        if args.device:
            args.candidates = [d.strip() for d in args.device.split(",") if d.strip()]
            hub.cam = args.device
        else:
            found = find_devices(args.name)
            args.candidates = [d for d, _ in found]; hub.cam = found[0][1]
        print("camera '%s': trying %s (the first node that delivers frames is used)" % (hub.cam, ", ".join(args.candidates)))
    try:                                   # claim the port BEFORE opening the camera: a failed start leaves nothing behind
        srv = ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(hub))
    except OSError as e:
        raise SystemExit("port %d is busy (%s): an older usbcam_server is still running. Stop it with:\n"
                         "  pkill -f '[u]sbcam_server.py'; pkill -f '[f]fmpeg.*image2pipe'   (brackets: the pattern must not match the shell running it)" % (args.port, e))
    threading.Thread(target=capture_loop, args=(hub, args), daemon=True).start()
    print("serving http://0.0.0.0:%d/stream  (Ctrl-C to stop)" % args.port)
    sys.stdout.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
