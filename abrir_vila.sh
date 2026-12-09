#!/bin/sh
cd "$(dirname "$0")"
(sleep 2; xdg-open http://127.0.0.1:4790 2>/dev/null || open http://127.0.0.1:4790 2>/dev/null) &
python3 vila.py
