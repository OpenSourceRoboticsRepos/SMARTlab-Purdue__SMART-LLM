#!/bin/bash
# Runs the demo on a virtual X display (cv2.imshow of the upstream script needs one).
# No "exec": xvfb-run never gets the ready signal of Xvfb when it is process 1 of the container.
xvfb-run -a -s "-screen 0 1280x1100x24" python docker/smartllm_demo.py "$@"
exit $?
