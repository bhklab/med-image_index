#!/bin/sh
# Empty credential and index dirs for the blind Pixi environment.
set -eu
root="${PIXI_PROJECT_ROOT:-.}"
mkdir -p "$root/.blind/hf" "$root/.blind/gh" "$root/.blind/no-published-index"
