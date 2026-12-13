#!/usr/bin/env bash
# On-demand installer for unmodified third-party upstream skill packs.
# These packs are intentionally NOT vendored into this personal repository.
# Uncomment the lines you need and run: bash scripts/install_external.sh

set -euo pipefail

echo "=== External Upstream Skills Installer ==="
echo "Tip: Use 'npx skills add <owner/repo>' to interactively pick specific skills and target agents."
echo

# --- Obsidian official/community skills (markdown, bases, cli, json-canvas) ---
# npx skills add kepano/obsidian-skills

# --- Baoyu content/media skills (baoyu-url-to-markdown, baoyu-image-gen, baoyu-translate, etc.) ---
# npx skills add JimLiu/baoyu-skills

# --- Rigorous engineering workflow (pstack) ---
# npx skills add backnotprop/pstack
# agy plugin install https://github.com/backnotprop/pstack

# --- Browser QA & engineering suite (gstack) ---
# npx skills add garrytan/gstack

# --- Diagram & slide helpers ---
# npx skills add brucevanfdm/bruce-drawio

# --- Frontend reference skills (install per-project when needed) ---
# npx skills add vercel-labs/agent-skills
