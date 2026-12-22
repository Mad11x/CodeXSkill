#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="${SOURCE_DIR:-$HOME/.codex/skills/comment-template}"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="$REPO_DIR/comment-template"

if [[ ! -d "$SOURCE_DIR" ]]; then
  echo "Source skill not found: $SOURCE_DIR" >&2
  exit 1
fi

# Reject old installations that still embed the generator.
if [[ ! -s "$SOURCE_DIR/scripts/ensure_mockup.py" ]] || ! grep -Fq '](scripts/ensure_mockup.py)' "$SOURCE_DIR/SKILL.md"; then
  echo "Source predates the on-demand installer. Update it before syncing." >&2
  exit 1
fi

# Never copy an installation from before the split back over the new skill.
if grep -Eq '^## (Apply Rules|RT Rules)$|rt_work_item[.]' "$SOURCE_DIR/SKILL.md" ||
   [[ -e "$SOURCE_DIR/scripts/rt_work_item.py" || -e "$SOURCE_DIR/scripts/rt_work_item.js" || -e "$SOURCE_DIR/scripts/rt_work_item.swift" ]]; then
  echo "Source still contains Apply or RT creation. Update comment-template before syncing." >&2
  exit 1
fi

mkdir -p "$TARGET_DIR"
if [[ ! "$SOURCE_DIR" -ef "$TARGET_DIR" ]]; then
  rsync -a --delete \
    --exclude '.DS_Store' \
    --exclude '/references/mockup.md' \
    --exclude '/references/prompts.md' \
    --exclude '/scripts/utui_upload.swift' \
    "$SOURCE_DIR/" "$TARGET_DIR/"
fi

cd "$REPO_DIR"
python3 scripts/build.py
git add -- comment-template
if git diff --quiet --cached --exit-code -- comment-template; then
  echo "No skill changes to sync."
  exit 0
fi

git commit -m "Sync comment-template skill" -- comment-template
git push origin main

echo "Synced comment-template skill to GitHub."
