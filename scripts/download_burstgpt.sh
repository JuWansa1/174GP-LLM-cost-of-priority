#!/usr/bin/env bash
# Download the BurstGPT release v2.0 files used by this project into data/raw/.
# Source: https://github.com/HPMLL/BurstGPT (CC-BY-4.0)
set -euo pipefail
cd "$(dirname "$0")/../data/raw"
for f in BurstGPT_1.csv BurstGPT_3.csv; do
  curl -L -o "$f" "https://github.com/HPMLL/BurstGPT/releases/download/v2.0/$f"
done
# Expected SHA-256:
# 4bb3783693d0a435686fbfc885615d2349bd067239079fa4b749f2e679e12122  BurstGPT_1.csv
# 2299986a07388aa303ec2c41d1131e756db650a39ed6ef9dfe7cc3d7f9a43b8f  BurstGPT_3.csv
shasum -a 256 BurstGPT_1.csv BurstGPT_3.csv
