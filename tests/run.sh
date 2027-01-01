#!/bin/bash
# End-to-end tests with a real Blender. Takes about a minute on an Apple M4.  bash tests/run.sh
set -u
cd "$(dirname "$0")/.."
BL="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; fail=0
ok(){ if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
echo '{"samples": 4, "max_bounces": 2}' > "$T/s.json"
"$BL" -b --factory-startup -P examples/make_demo.py -- "$T/demo.blend" > "$T/make.log" 2>&1
R=(python3 scripts/render.py "$T/demo.blend" --settings "$T/s.json" --percent 20 --blender "$BL")

"${R[@]}" --frames 1-6 --chunk 3 --out "$T/a" > "$T/a1.log" 2>&1 & P=$!
for _ in $(seq 120); do [ -f "$T/a/0002.png" ] && break; sleep .25; done
"${R[@]}" --frames 1-6 --out "$T/a" > "$T/a2.log" 2>&1
ok "a second render in the same folder is refused" 'grep -q "Another render" "$T/a2.log"'
kill -TERM $P; wait $P
ok "stopping leaves no lock behind" '[ ! -e "$T/a/_lock" ]'
ok "stopping remembers the unchecked frames" '[ -s "$T/a/_unchecked" ]'
echo 999999 > "$T/a/_lock"
"${R[@]}" --frames 1-6 --chunk 3 --out "$T/a" > "$T/a3.log" 2>&1
ok "resume ignores a dead lock and finishes all frames" '[ "$(ls "$T/a"/0*.png | wc -l)" -eq 6 ]'
ok "resume skips finished frames" '! grep -q "^6 frames, 0 already" "$T/a3.log"'
ok "healthy frames pass the check" 'grep -q "ok (diff" "$T/a3.log" && ! grep -q BAD "$T/a3.log"'
"${R[@]}" --frames 1-6 --out "$T/a" > "$T/a4.log" 2>&1
ok "a finished job has nothing to do" 'grep -q "Nothing to do" "$T/a4.log"'

"${R[@]}" --frames 1-8 --chunk 8 --setup tests/go_bad_after.py --out "$T/b" > "$T/b.log" 2>&1
ok "corruption is found, set aside and redone" 'grep -q BAD "$T/b.log" && [ "$(ls "$T/b"/_suspect/*/*.png | wc -l)" -eq 8 ] && [ "$(ls "$T/b"/0*.png | wc -l)" -eq 8 ]'

rm "$T/a/0003.png"; head -c 300 "$T/a/0004.png" > "$T/x" && mv "$T/x" "$T/a/0004.png"
python3 scripts/check.py "$T/a" 1-6 --blender "$BL" > "$T/c.log"; code=$?
ok "check.py reports missing and broken frames" '[ $code -eq 1 ] && grep -q "missing 1 \[3\]" "$T/c.log" && grep -q "unreadable 1 \[4\]" "$T/c.log"'

python3 scripts/bench.py "$T/demo.blend" --frames 10 --percent 20 --ref-samples 64 --out "$T/n" --blender "$BL" > "$T/n.log" 2>&1; code=$?
ok "bench.py writes its three files" '[ $code -eq 0 ] && [ -s "$T/n/settings.json" ] && [ -s "$T/n/report.json" ] && [ -s "$T/n/compare.png" ]'
[ $fail -eq 0 ] && echo "All passed" || { tail -n 15 "$T"/*.log; exit 1; }
