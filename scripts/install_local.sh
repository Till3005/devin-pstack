#!/bin/bash
# install_local.sh — zero-auth local install of devin-pstack for Devin Desktop.
#
# Symlinks every skill into Devin's user-level skill directory so they appear
# as bare slash commands (/swarm, /poteto-mode, ...) in every Desktop session.
# Linked, not copied: edits in this repo apply to the next session immediately.
#
# No CLI auth, no GitHub access, no account management required.
# Usage: bash scripts/install_local.sh [--uninstall] [--status]

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="$REPO_ROOT/skills"
TARGET_DIR="$HOME/.config/devin/skills"
AGENTS_SRC="$REPO_ROOT/agents"
AGENTS_TARGET_DIR="$HOME/.config/devin/agents"

link_name() { basename "$1"; }

do_status() {
  local linked=0 missing=0 stale=0
  for skill in "$SKILLS_SRC"/*/; do
    [ -d "$skill" ] || continue
    name="$(link_name "$skill")"
    target="$TARGET_DIR/$name"
    if [ -L "$target" ] && [ "$(readlink "$target")" = "${skill%/}" ]; then
      linked=$((linked+1))
    elif [ -e "$target" ]; then
      stale=$((stale+1)); echo "stale (not our link): $name"
    else
      missing=$((missing+1))
    fi
  done
  local alinked=0 amissing=0
  if [ -d "$AGENTS_SRC" ]; then
    for agent in "$AGENTS_SRC"/*.md; do
      [ -f "$agent" ] || continue
      atarget="$AGENTS_TARGET_DIR/$(basename "$agent")"
      if [ -L "$atarget" ] && [ "$(readlink "$atarget")" = "$agent" ]; then
        alinked=$((alinked+1))
      else
        amissing=$((amissing+1))
      fi
    done
  fi
  echo "linked=$linked missing=$missing stale=$stale agents_linked=$alinked agents_missing=$amissing target=$TARGET_DIR"
}

do_install() {
  mkdir -p "$TARGET_DIR"
  local count=0 already=0 collisions=0
  for skill in "$SKILLS_SRC"/*/; do
    [ -d "$skill" ] || continue
    name="$(link_name "$skill")"
    target="$TARGET_DIR/$name"
    if [ -L "$target" ] && [ "$(readlink "$target")" = "${skill%/}" ]; then
      already=$((already+1))  # already ours
      continue
    fi
    if [ -e "$target" ] || [ -L "$target" ]; then
      echo "skip (exists, not ours): $name — remove it first if you want the pstack version"
      collisions=$((collisions+1))
      continue
    fi
    ln -s "${skill%/}" "$target"
    count=$((count+1))
  done
  echo "installed $count new skills ($already already linked, $collisions collisions skipped)"
  if [ -d "$AGENTS_SRC" ]; then
    mkdir -p "$AGENTS_TARGET_DIR"
    acount=0
    for agent in "$AGENTS_SRC"/*.md; do
      [ -f "$agent" ] || continue
      aname="$(basename "$agent")"
      atarget="$AGENTS_TARGET_DIR/$aname"
      if [ -L "$atarget" ] && [ "$(readlink "$atarget")" = "$agent" ]; then continue; fi
      if [ -e "$atarget" ]; then echo "skip agent (exists): $aname"; continue; fi
      ln -s "$agent" "$atarget"
      acount=$((acount+1))
    done
    echo "installed $acount subagent profiles"
  fi
  echo "verify with: devin skills list | grep swarm"
  echo "then open a new Desktop session and type /"
}

do_uninstall() {
  local count=0
  for skill in "$SKILLS_SRC"/*/; do
    [ -d "$skill" ] || continue
    name="$(link_name "$skill")"
    target="$TARGET_DIR/$name"
    if [ -L "$target" ] && [ "$(readlink "$target")" = "${skill%/}" ]; then
      rm "$target"
      count=$((count+1))
    fi
  done
  if [ -d "$AGENTS_SRC" ]; then
    for agent in "$AGENTS_SRC"/*.md; do
      [ -f "$agent" ] || continue
      atarget="$AGENTS_TARGET_DIR/$(basename "$agent")"
      if [ -L "$atarget" ] && [ "$(readlink "$atarget")" = "$agent" ]; then
        rm "$atarget"
        count=$((count+1))
      fi
    done
  fi
  echo "removed $count links"
}

case "${1:-install}" in
  --uninstall) do_uninstall ;;
  --status) do_status ;;
  *) do_install ;;
esac
