#!/bin/sh
# Install Job Seeker for the current user: the app in ~/.local/opt/job-seeker, a menu entry and an icon.
# Run from the unpacked folder:  ./install.sh      Remove:  ./install.sh --uninstall
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
OPT="$HOME/.local/opt/job-seeker"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
BIN="$HOME/.local/bin"

if [ "$1" = "--uninstall" ]; then
  pkill -f "$OPT/job-seeker" 2>/dev/null || true
  rm -rf "$OPT" "$APPS/job-seeker.desktop" "$ICONS/job-seeker.png" "$BIN/job-seeker"
  rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/job-seeker.desktop"
  echo "Job Seeker removed. Your data is still in ~/.local/share/job-seeker (delete it to remove everything)."
  exit 0
fi

pkill -f "$OPT/job-seeker" 2>/dev/null || true
mkdir -p "$OPT" "$APPS" "$ICONS" "$BIN"
cp "$HERE/job-seeker" "$OPT/job-seeker"
chmod +x "$OPT/job-seeker"
cp "$HERE/job-seeker.png" "$ICONS/job-seeker.png"
ln -sf "$OPT/job-seeker" "$BIN/job-seeker"
cat > "$APPS/job-seeker.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Job Seeker
Comment=Your daily job search
Exec=$OPT/job-seeker
Icon=job-seeker
Terminal=false
Categories=Office;Utility;
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
echo "Job Seeker installed. Open it from your applications menu, or run: job-seeker"
nohup "$OPT/job-seeker" >/dev/null 2>&1 &
