#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
"$root/build.sh"
export SUPERCODER_HOME="$root/tests/out/home-tui"
export SOSO_LLM_API_KEY=test-key
rm -rf "$SUPERCODER_HOME"
cp -f "$root/tests/fixtures/oc-fixture.txt" /tmp/oc-fixture.txt
python3 "$root/tests/mock_llm.py" 7422 "$root/tests/guiones/read_then_stop.json" &
pid=$!
sleep 0.4
mkdir -p "$root/tests/out/tui-work"
out=$(cd "$root/tests/out/tui-work" && printf 'lee /tmp/oc-fixture.txt\ns\nexit\n' | "$root/out/linux/bin/supercoder")
kill "$pid" 2>/dev/null || true
echo "$out" | grep -q 'external_directory'
echo "$out" | grep -q '↳ read'
echo "$out" | grep -q 'terminado'
echo "linux TUI session + mock E2E OK"

python3 "$root/tests/test_tui_question.py" "$root/out/linux/bin/supercoder"
python3 "$root/tests/test_tui_terminal.py" "$root/out/linux/bin/supercoder"
python3 "$root/tests/test_tui_composer.py" "$root/out/linux/bin/supercoder"
python3 "$root/tests/test_tui_clipboard.py" "$root/out/linux/bin/supercoder"
python3 "$root/tests/test_tui_path.py" "$root/out/linux/bin/supercoder"
