#!/bin/bash
# Agent comprehension test on Scooby (role A) with a hard no-audio interlock.
# The plugin refuses to open a session while any process named nalp-say.py exists,
# so a harmless placeholder with that name makes audio impossible for the whole test.
cd ~/.hermes/cache/scratch/nalp-eff || exit 2
bash -c 'exec -a nalp-say.py-interlock sleep 600' &
IL=$!
sleep 1
echo "interlock pid $IL; pgrep sees: $(pgrep -f nalp-say.py | tr '\n' ' ')"
if ! pgrep -f nalp-say.py > /dev/null; then echo "interlock not visible, stopping"; kill $IL; exit 3; fi
echo "volume before: $(osascript -e 'output volume of (get volume settings)')"
BEFORE=$(ls ~/.hermes/neura1337/link-kit/runs | wc -l | tr -d ' ')
S=$(date +%s)
hermes chat --query-file scooby-prompt.txt -Q -t nalp-link --max-turns 12 > scooby-agent-out.txt 2> scooby-agent-err.txt
echo "chat rc=$? wall=$(( $(date +%s) - S ))s"
kill $IL
sleep 1
echo "volume after: $(osascript -e 'output volume of (get volume settings)')"
echo "run files before/after: $BEFORE/$(ls ~/.hermes/neura1337/link-kit/runs | wc -l | tr -d ' ')"
echo "nalp processes left: $(pgrep -f 'nalp-say|batch4' | wc -l | tr -d ' ')"
