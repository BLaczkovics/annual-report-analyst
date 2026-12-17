#!/bin/sh
# Download the models in models.txt, unless the tested version is already there.
set -eu

installed() {
    ollama list </dev/null | awk -v name="$1" '$1 == name {print $2}'
}

while read -r name id; do
    case "$name" in '' | '#'*) continue ;; esac
    if [ "$(installed "$name")" = "$id" ]; then
        echo "$name: already there"
        continue
    fi
    echo "$name: downloading"
    ollama pull "$name" </dev/null
    if [ "$(installed "$name")" = "$id" ]; then
        echo "$name: done"
    else
        echo "WARNING: $name is not the tested version $id. Answers may differ from the results."
    fi
done <"$(dirname "$0")/models.txt"
