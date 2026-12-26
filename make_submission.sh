#!/bin/bash
# Every folder of the submission except untrained/, in one go: bash make_submission.sh <kit>/round-2/data/open_round submission
# untrained/ asks the model about every field and takes hours on a processor: python bare.py --data <set> --out submission/untrained
set -eo pipefail
go() { echo "== $1"; python run.py --data "$data" --out "$out/$1" "${@:2}" | tail -1; }
data=$1 out=$2
go full
go off --arm off
go on --arm on
go card_off --arm card_off
for n in 0 1 3 6 12; do go curve/n$n --curve $n; done
for i in 1 2 3 4 5; do go runs/$i; done # five separate processes, nothing shared
