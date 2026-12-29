#!/usr/bin/env bash
# The runs behind the re-pilots of issue 426 (issues 454, 456, 457) and the kagome pilot (issue 423), one part at a time.
#
#     bash spikes/repilots_426.sh nmr 1.0            # issue 454, field in tesla: 1.0 or 2.0
#     bash spikes/repilots_426.sh ensemble           # issue 457, needs the member files (see below)
#     bash spikes/repilots_426.sh syk85              # issue 456, 40 qubits only
#     bash spikes/repilots_426.sh kagome folded      # issue 423, site order: folded or rowmajor
#     bash spikes/repilots_426.sh kagome-bm4 folded
#
# Each part prints to stdout. What the committed runs printed is in spikes/repilots_426/. PYTHON names the
# interpreter (default: uv run --frozen --group dev python). The ensemble reads its six member files from
# ENSEMBLE_DIR; `spikes/molecular_ensemble.py molecules` rebuilds them, and the script refuses other terms.
set -eu
cd "$(dirname "$0")/.."
read -r -a py <<< "${PYTHON:-uv run --frozen --group dev python}"
run() { echo "\$ $*"; "${py[@]}" "$@"; }
echo "commit $(git rev-parse HEAD), part: $*"
part=$1; shift
case $part in
nmr)
  export NMR_B0=$1 NMR_RESULTS=repilots_426/nmr_${1}T_circuits.jsonl
  rm -f "spikes/$NMR_RESULTS"
  s=spikes/nmr_spins.py
  run $s checks
  run $s census
  for f in file-2 size-2 pair-2; do run $s search $f 2; done
  run $s tune file-2 plain 0
  run $s tune size-2 single 0
  run $s tune size-2 pair 0
  run $s tune size-2 pair 2
  run $s tune pair-2 single 0
  run $s tune size-4 pair 0
  if [ "$1" = 1.0 ]; then  # without ancillas, at the precision the tuner chose with two
    run $s one size-2 pair 3 0 3.6803672593993616e-05
  fi
  run $s report
  ;;
ensemble)
  export ENSEMBLE_TIME_FACTOR=3.0
  run spikes/molecular_ensemble.py census
  run spikes/molecular_ensemble.py structure
  ;;
syk85)
  s=spikes/syk_dots.py
  run $s census --size 8 5
  run $s work --size 8 5 --grouping halves greedy --order 2 --expansion 2 --t 0.4 --cap 240000000
  ;;
kagome)  # every position the tuner tries for the seven groups
  run spikes/kagome_hubbard.py census
  run spikes/kagome_hubbard.py work --sites "$1" --order 4 --middle 0 1 2 3 4 5 6 --cap 240000000
  ;;
kagome-bm4)
  run spikes/kagome_hubbard.py work --sites "$1" --order bm4 --middle 0 1 --cap 240000000
  ;;
*) echo "unknown part $part" >&2; exit 2 ;;
esac
