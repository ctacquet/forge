#!/usr/bin/env bash
# Prints the number of the next release and writes notes.md, from the commits since the last one; prints nothing when there is nothing to publish.
# "feat: ..." 1.2.3 -> 1.3.0; "feat!: ..." or BREAKING CHANGE -> 2.0.0; "docs:", "test:", "ci:", "chore:", "style:", "refactor:" nothing; any other message -> 1.2.4.
set -euo pipefail
last=$(git describe --tags --abbrev=0 --match 'v[0-9]*')
IFS=. read -r major minor patch <<< "${last#v}"

# the same files in the zip: nothing new for anyone
old=$(mktemp -d) new=$(mktemp -d)
git archive "$last" | tar -x -C "$old"
git archive HEAD | tar -x -C "$new"
diff -rq "$old" "$new" > /dev/null && exit 0

level=0
: > notes.md
for commit in $(git rev-list --no-merges --reverse "$last..HEAD"); do
  title=$(git log -1 --format=%s "$commit")
  kind=$(sed -nE 's/^([a-z]+)(\([^)]*\))?(!?):.*/\1\3/p' <<< "$title")
  size=1
  case "$kind" in
    *!) size=3 ;;
    feat) size=2 ;;
    docs|test|ci|chore|style|refactor|build) size=0 ;;
  esac
  if grep -q '^BREAKING CHANGE' <<< "$(git log -1 --format=%b "$commit")"; then size=3; fi
  if ((size)); then echo "- $(sed -E 's/^[a-z]+(\([^)]*\))?!?: *//' <<< "$title")" >> notes.md; fi
  if ((size > level)); then level=$size; fi
done
case $level in
  0) exit 0 ;;
  1) patch=$((patch + 1)) ;;
  2) minor=$((minor + 1)) patch=0 ;;
  3) major=$((major + 1)) minor=0 patch=0 ;;
esac
echo "$major.$minor.$patch"
