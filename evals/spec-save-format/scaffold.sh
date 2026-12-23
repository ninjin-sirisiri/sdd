#!/usr/bin/env bash
set -euo pipefail

# Start from an empty repository; the case supplies everything else in its prompt.
git init -q -b main
