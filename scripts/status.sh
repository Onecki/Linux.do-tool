#!/usr/bin/env bash
set -euo pipefail

echo "linuxdo-reader:         $(systemctl is-active linuxdo-reader 2>/dev/null || true)"
echo "linuxdo-browser:        $(systemctl is-active linuxdo-browser 2>/dev/null || true)"
echo "linuxdo-reader-daily:   $(systemctl is-active linuxdo-reader-daily.timer 2>/dev/null || true)"
echo "linuxdo-reader-expire:  $(systemctl is-active linuxdo-reader-expire.timer 2>/dev/null || true)"
