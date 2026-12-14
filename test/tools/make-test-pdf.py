#!/usr/bin/env python3
"""Builds a small test PDF with an embedded invoice XML (as ZUGFeRD / Factur-X does).

Usage: make-test-pdf.py INVOICE.xml OUT.pdf

The result is a test fixture for the Action, not a PDF/A-3 file: it has a visible page,
an embedded file named factur-x.xml (compressed, as in real ZUGFeRD PDFs), an /AF entry
and an /EmbeddedFiles name tree. Standard library only.
"""
import sys
import zlib


def build(xml: bytes) -> bytes:
    text = b"BT /F1 14 Tf 72 760 Td (Testrechnung mit eingebetteter XML / test invoice) Tj ET"
    packed = zlib.compress(xml, 9)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles << /Names [(factur-x.xml) 6 0 R] >> >>"
        b" /AF [6 0 R] >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Filespec /F (factur-x.xml) /UF (factur-x.xml) /AFRelationship /Alternative"
        b" /EF << /F 7 0 R /UF 7 0 R >> >>",
        b"<< /Type /EmbeddedFile /Subtype /text#2Fxml /Filter /FlateDecode /Length %d"
        b" /Params << /Size %d >> >>\nstream\n" % (len(packed), len(xml)) + packed + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        pdf = build(f.read())
    with open(sys.argv[2], "wb") as f:
        f.write(pdf)
