#!/usr/bin/env bash
# Build dist/edupymac-<version>.dmg (Apple Silicon, ad-hoc signed).
#
#   scripts/package_macos.sh
#
# The IDE runs on Briefcase's Python. Students' programs run on a uv standalone Python
# (it has tkinter/turtle) copied into Contents/Resources/student-python, with the
# libraries below; see edupymac.backend.student_python().
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

STUDENT_PACKAGES=(lycee numpy matplotlib scipy sympy pandas pillow
  pygame scikit-learn folium pyserial mysql-connector-python opencv-python pyopengl)
BRIEFCASE=(uvx --python 3.13 briefcase)

rm -rf build/edupymac
QT_QPA_PLATFORM=offscreen uv run python scripts/make_icns.py build/icon/edupymac.icns
"${BRIEFCASE[@]}" create macOS app --no-input

app=build/edupymac/macos/app/edupymac.app
student="$app/Contents/Resources/student-python"
uv python install 3.13
root=$("$(uv python find --managed-python 3.13)" -c "import sys; print(sys.base_prefix)")
cp -R "$root" "$student"
rm -f "$student"/lib/python3.13/EXTERNALLY-MANAGED  # let the app's pip install modules
"$student/bin/python3" -m ensurepip --upgrade >/dev/null
"$student/bin/python3" -m pip install --no-cache-dir --no-warn-script-location \
  "${STUDENT_PACKAGES[@]}"
"$student/bin/python3" -c "import tkinter, turtle, lycee, numpy, matplotlib, scipy, sympy, pandas, PIL,\
  pygame, sklearn, folium, serial, mysql.connector, cv2, OpenGL"

# DB Browser for SQLite lives inside the app, so trashing edupymac.app removes it too; see
# edupymac.tools.sqlite.find_sqlite_browser(). Briefcase only re-signs Resources and
# Frameworks, so in Contents/Helpers it keeps its notarized Developer ID signature.
helpers="$app/Contents/Helpers"
uv run python -c "import sys; from edupymac.tools.sqlite import install_sqlite_browser as i; i(sys.argv[1])" "$helpers"
codesign --verify --deep --strict "$helpers/DB Browser for SQLite.app"

"${BRIEFCASE[@]}" build macOS app --no-input
"${BRIEFCASE[@]}" package macOS app --adhoc-sign --no-input
ls -lh dist/*.dmg
