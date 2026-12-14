#!/usr/bin/env bash
# Builds the two ZUGFeRD test PDFs from the CII sample, so the repository holds no binary files.
#   test/invoices/valid/zugferd-xrechnung.pdf   embeds xrechnung-cii.xml as it is
#   test/invoices/broken/zugferd-fehlerhaft.pdf embeds the same XML without BuyerReference (BR-DE-15)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
py="$(command -v python3 || command -v python)"
src="$here/invoices/valid/xrechnung-cii.xml"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
"$py" -I "$here/tools/make-test-pdf.py" "$src" "$here/invoices/valid/zugferd-xrechnung.pdf"
grep -v '<ram:BuyerReference>' "$src" > "$tmp"
"$py" -I "$here/tools/make-test-pdf.py" "$tmp" "$here/invoices/broken/zugferd-fehlerhaft.pdf"
