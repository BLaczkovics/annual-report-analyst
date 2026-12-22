#!/bin/bash
# How the work was committed: commits and changed files between the milestones, merges and tags.
cd "$(dirname "$0")/../../.." || exit 1
echo "| Milestone | Date | Commits | Files in a commit, median | Merged with |"
echo "|---|---|---|---|---|"
last=""
for tag in $(git tag --sort=creatordate --format="%(refname)") HEAD; do
    range=${last:+$last..}$tag
    count=$(git rev-list --count --no-merges "$range")
    [ "$count" = 0 ] && continue
    files=$(for c in $(git rev-list --no-merges "$range"); do git show --format= --name-only "$c" | wc -l; done | sort -n | awk '{a[NR]=$1} END {print a[int((NR+1)/2)]}')
    merge=$(git log -1 --merges --format=%s "$tag")
    [ "$(git rev-list --count --merges "$range")" = 0 ] && merge="no merge"
    echo "| ${tag#refs/tags/} | $(git log -1 --format=%as "$tag") | $count | $files | $merge |"
    last=$tag
done
echo
echo "Commits in all, without merges: $(git rev-list --count --no-merges HEAD)"
