#!/usr/bin/env python3
"""Checks XRechnung (UBL/CII) and ZUGFeRD invoices with the official KoSIT validator.

Reads its settings from environment variables (set by action.yml), writes GitHub
annotations, a job summary and step outputs, and exits 1 when the check fails.
Only the Python standard library is used.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib

SITE = "https://rechnungpasst.de"
REF = "von=github-action"

# Rules that have an explanation page on rechnungpasst.de (as of December 2026).
RULE_PAGES = {
    "br-10", "br-11", "br-26", "br-27", "br-49", "br-co-10", "br-co-16", "br-de-1",
    "br-de-15", "br-de-16", "br-de-2", "br-de-23-a", "br-de-3", "br-de-4", "br-de-5",
    "br-de-6", "br-de-7", "br-de-tmp-32", "br-e-10", "br-tmp-2", "br-tmp-4", "br-tmp-5",
    "br-tmp-6", "br-tmp-7", "cii-sr-465", "cii-sr-466", "cii-sr-475", "peppol-en16931-r008",
}

NS = {
    "rep": "http://www.xoev.de/de/validator/varl/1",
    "s": "http://www.xoev.de/de/validator/framework/1/scenarios",
}

INVOICE_ROOTS = {
    "{urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100}CrossIndustryInvoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote",
}

ZUGFERD1_ROOT = "{urn:ferd:CrossIndustryDocument:invoice:1p0}CrossIndustryDocument"

MAX_STREAM = 50 * 1024 * 1024  # never inflate more than 50 MB from one PDF stream

TEXT = {
    "de": {
        "title": "E-Rechnungen geprüft",
        "rules": "Prüfregeln: KoSIT-Validator {v}, Konfiguration {c} (XRechnung 3.0.2 und EN 16931)",
        "col_file": "Datei", "col_result": "Ergebnis", "col_format": "Format", "col_notes": "Befunde",
        "ok": "✅ gültig", "ok_warn": "⚠️ gültig mit Warnungen", "fail": "❌ ungültig",
        "unsupported": "➖ kein passendes Regelwerk", "error": "❌ nicht prüfbar",
        "counts": "{n} geprüft · {p} gültig · {f} ungültig · {w} Warnungen",
        "nothing": "Keine Dateien gefunden für: {pat}",
        "no_xml_in_pdf": "Im PDF wurde keine eingebettete XRechnung-/ZUGFeRD-XML gefunden.",
        "encrypted": "Das PDF ist verschlüsselt; die eingebettete XML kann nicht gelesen werden.",
        "not_invoice": "Die Datei ist keine UBL- oder CII-Rechnung.",
        "no_scenario": "Kein passendes Regelwerk: Die Rechnung ist weder XRechnung 3.0 noch EN 16931 "
                       "(zum Beispiel ZUGFeRD MINIMUM, BASIC WL, BASIC oder EXTENDED).",
        "no_report": "Der Validator hat keinen Prüfbericht geschrieben.",
        "zugferd1": "ZUGFeRD 1.0 wird nicht unterstützt; die KoSIT-Regeln prüfen ZUGFeRD ab Version 2 (EN 16931).",
        "profile": "Profil",
        "more": "… und {n} weitere Befunde im Prüfbericht",
        "footer": "Einzelne Rechnung im Browser prüfen und Fehler erklärt bekommen: "
                  "[rechnungpasst.de]({site}/?{ref}). "
                  "Bestehen Ihre Rechnungen auch XRechnung 4.0? "
                  "[Pilot für Hersteller von Rechnungssoftware]({site}/entwickler?{ref}).",
        "rule_link": "Erklärung",
    },
    "en": {
        "title": "E-invoices checked",
        "rules": "Rules: KoSIT validator {v}, configuration {c} (XRechnung 3.0.2 and EN 16931)",
        "col_file": "File", "col_result": "Result", "col_format": "Format", "col_notes": "Findings",
        "ok": "✅ valid", "ok_warn": "⚠️ valid with warnings", "fail": "❌ invalid",
        "unsupported": "➖ no matching rule set", "error": "❌ could not be checked",
        "counts": "{n} checked · {p} valid · {f} invalid · {w} warnings",
        "nothing": "No files found for: {pat}",
        "no_xml_in_pdf": "No embedded XRechnung/ZUGFeRD XML found in the PDF.",
        "encrypted": "The PDF is encrypted; the embedded XML cannot be read.",
        "not_invoice": "The file is not a UBL or CII invoice.",
        "no_scenario": "No matching rule set: the invoice is neither XRechnung 3.0 nor EN 16931 "
                       "(for example ZUGFeRD MINIMUM, BASIC WL, BASIC or EXTENDED).",
        "no_report": "The validator wrote no report.",
        "zugferd1": "ZUGFeRD 1.0 is not supported; the KoSIT rules cover ZUGFeRD 2 and later (EN 16931).",
        "profile": "profile",
        "more": "… and {n} more findings in the report",
        "footer": "Check a single invoice in your browser, with errors explained: "
                  "[rechnungpasst.de]({site}/?{ref}) (German). "
                  "Will your invoices pass XRechnung 4.0? "
                  "[Pilot for invoicing software makers]({site}/entwickler?{ref}).",
        "rule_link": "explained",
    },
}


# ---------------------------------------------------------------- helpers

def env(name, default=""):
    return os.environ.get(name, default).strip()


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")
    else:
        print(f"[output] {name}={value}")


def esc_data(s):
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def esc_prop(s):
    return esc_data(s).replace(":", "%3A").replace(",", "%2C")


def annotate(kind, file, title, message):
    print(f"::{kind} file={esc_prop(file)},title={esc_prop(title)}::{esc_data(message)}")


def md(s):
    """Escape text for a Markdown table cell."""
    return s.replace("|", "\\|").replace("\n", " ").strip()


def rule_url(code):
    slug = (code or "").strip().lower()
    return f"{SITE}/regeln/{slug}?{REF}" if slug in RULE_PAGES else None


def root_tag(data):
    """Returns the root element's tag of an XML byte string, or None."""
    try:
        for _event, elem in ET.iterparse(_BytesReader(data), events=("start",)):
            return elem.tag
    except ET.ParseError:
        return None
    return None


class _BytesReader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def read(self, n=-1):
        if n is None or n < 0:
            n = len(self.data) - self.pos
        chunk = self.data[self.pos:self.pos + n]
        self.pos += len(chunk)
        return chunk


# ---------------------------------------------------------------- PDF

_OBJ_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj\s*<<((?:(?!endobj).)*?)>>\s*stream(?:\r\n|\n|\r)", re.S)


def _inflate(raw):
    d = zlib.decompressobj()
    out = d.decompress(raw, MAX_STREAM)
    if d.unconsumed_tail:
        return None  # larger than our limit: not an invoice XML we want
    return out


def pdf_invoice_xml(path):
    """Finds the invoice XML embedded in a ZUGFeRD / Factur-X / XRechnung PDF.

    Returns (xml_bytes, error_key). Embedded files are always stored as streams in
    top-level objects, so scanning all streams for an invoice root element finds them
    whatever the PDF's cross-reference layout.
    """
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"%PDF"):
        return None, "not_invoice"
    if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", data) or re.search(rb"/Encrypt\s*<<", data):
        return None, "encrypted"
    candidates, old = [], False
    for m in _OBJ_RE.finditer(data):
        head = m.group(3)
        start = m.end()
        length = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", head)
        if length and start + int(length.group(1)) <= len(data):
            raw = data[start:start + int(length.group(1))]
        else:
            end = data.find(b"endstream", start)
            if end < 0:
                continue
            raw = data[start:end]
        filters = re.findall(rb"/(\w+Decode)\b", head)
        if not filters:
            payload = raw
        elif filters == [b"FlateDecode"]:
            payload = _inflate(raw)
        else:
            continue
        if not payload:
            continue
        probe = payload.lstrip(b"\xef\xbb\xbf \t\r\n")
        if not probe.startswith(b"<"):
            continue
        tag = root_tag(payload)
        if tag == ZUGFERD1_ROOT:
            old = True
        if tag in INVOICE_ROOTS:
            preferred = b"EmbeddedFile" in head
            candidates.append((0 if preferred else 1, payload))
    if not candidates:
        return None, ("zugferd1" if old else "no_xml_in_pdf")
    candidates.sort(key=lambda c: c[0])
    return candidates[0][1], None


# ---------------------------------------------------------------- inputs

def expand(patterns):
    files, missing = [], []
    for pat in patterns:
        hits = [p for p in glob.glob(pat, recursive=True) if os.path.isfile(p)]
        if not hits:
            missing.append(pat)
        files.extend(hits)
    seen, unique = set(), []
    for p in files:
        key = os.path.normcase(os.path.abspath(p))
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return sorted(unique), missing


def find_java():
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        for name in ("java", "java.exe"):
            cand = os.path.join(java_home, "bin", name)
            if os.path.isfile(cand):
                return cand
    return shutil.which("java")


# ---------------------------------------------------------------- report

def read_report(path):
    tree = ET.parse(path)
    root = tree.getroot()
    matched = root.find("rep:scenarioMatched", NS)
    scenario = None
    if matched is not None:
        name = matched.find("s:scenario/s:name", NS)
        scenario = name.text.strip() if name is not None and name.text else None
    accepted = root.find("rep:assessment/rep:accept", NS) is not None
    messages = []
    for msg in root.iter(f"{{{NS['rep']}}}message"):
        text = " ".join("".join(msg.itertext()).split())
        code = msg.get("code") or ""
        if code and text.startswith(f"[{code}]"):
            text = text[len(code) + 2:]
        text = text.strip().lstrip("-").strip()
        messages.append({"level": (msg.get("level") or "error").lower(), "code": code, "text": text})
    return {"scenario": scenario, "accepted": accepted, "messages": messages,
            "no_scenario": root.find("rep:noScenarioMatched", NS) is not None}


def profile_id(xml_path):
    """The invoice's specification identifier (BT-24), or None."""
    try:
        root = ET.parse(xml_path).getroot()
    except ET.ParseError:
        return None
    el = root.find("{*}CustomizationID")
    if el is None:
        el = root.find(".//{*}GuidelineSpecifiedDocumentContextParameter/{*}ID")
    return el.text.strip() if el is not None and el.text and el.text.strip() else None


def short_format(scenario):
    if not scenario:
        return ""
    name = scenario.replace("EN16931 XRechnung", "XRechnung").replace("EN16931", "EN 16931")
    return name.replace(" (", " ").replace(")", "")


# ---------------------------------------------------------------- main

def main():
    lang = env("INPUT_LANGUAGE", "de").lower()
    t = TEXT.get(lang, TEXT["de"])
    fail_on = env("INPUT_FAIL_ON", "error").lower()
    fail_unsupported = env("INPUT_FAIL_ON_UNSUPPORTED", "true").lower() == "true"
    jar, config = env("RP_VALIDATOR_JAR"), env("RP_CONFIG_DIR")
    workspace = os.path.realpath(env("GITHUB_WORKSPACE") or os.getcwd())
    report_dir = env("INPUT_REPORT_DIR") or os.path.join(env("RUNNER_TEMP") or tempfile.gettempdir(),
                                                          "rechnungpasst-reports")
    patterns = [p.strip() for p in re.split(r"[\r\n]+", env("INPUT_FILES")) if p.strip()]
    if fail_on not in ("error", "warning", "never"):
        print(f"::error title=rechnungpasst::fail-on must be error, warning or never, not '{fail_on}'")
        return 2
    if not patterns:
        print("::error title=rechnungpasst::Input 'files' is empty.")
        return 2

    files, missing = expand(patterns)
    for pat in missing:
        print(f"::warning title=rechnungpasst::{esc_data(t['nothing'].format(pat=pat))}")

    os.makedirs(report_dir, exist_ok=True)
    stage = tempfile.mkdtemp(prefix="rechnungpasst-")
    results = []          # one dict per input file, in input order
    to_validate = []      # (staged_path, result)
    for i, path in enumerate(files, 1):
        rel = os.path.relpath(os.path.realpath(path), workspace).replace(os.sep, "/")
        res = {"file": rel, "status": None, "format": "", "messages": [], "note": None}
        results.append(res)
        base = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.splitext(os.path.basename(path))[0])[:80]
        staged = os.path.join(stage, f"{i:04d}_{base}.xml")
        if path.lower().endswith(".pdf"):
            xml, err = pdf_invoice_xml(path)
            if err:
                res["status"], res["note"] = "error", t[err]
                continue
            res["format"] = "PDF"
            with open(staged, "wb") as f:
                f.write(xml)
        else:
            shutil.copyfile(path, staged)
        to_validate.append((staged, res))

    if to_validate:
        java = find_java()
        if not java:
            print("::error title=rechnungpasst::Java 11 or later was not found.")
            return 2
        cmd_base = [java, "-Dfile.encoding=UTF-8", "-jar", jar, "-s", os.path.join(config, "scenarios.xml"),
                    "-r", os.path.abspath(config), "-o", os.path.abspath(report_dir), "-h"]
        for start in range(0, len(to_validate), 200):
            chunk = [s for s, _ in to_validate[start:start + 200]]
            proc = subprocess.run(cmd_base + chunk, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf-8", errors="replace")
            if proc.returncode not in (0, 1, 2) or "Exception" in proc.stdout:
                print("::group::KoSIT validator output")
                print(proc.stdout)
                print("::endgroup::")

    for staged, res in to_validate:
        name = os.path.splitext(os.path.basename(staged))[0]
        rpt = os.path.join(report_dir, f"{name}-report.xml")
        if not os.path.isfile(rpt):
            res["status"], res["note"] = "error", t["no_report"]
            continue
        try:
            rep = read_report(rpt)
        except ET.ParseError:
            res["status"], res["note"] = "error", t["no_report"]
            continue
        fmt = short_format(rep["scenario"])
        if res["format"] == "PDF":
            res["format"] = f"ZUGFeRD/Factur-X: {fmt}" if fmt else "ZUGFeRD/Factur-X"
        else:
            res["format"] = fmt
        for m in rep["messages"]:
            m["text"] = m["text"].replace(staged, res["file"])
        res["messages"] = [m for m in rep["messages"] if m["level"] in ("error", "fatal", "warning")]
        if rep["no_scenario"]:
            tag = None
            with open(staged, "rb") as f:
                tag = root_tag(f.read())
            if tag in INVOICE_ROOTS:
                res["status"], res["note"] = "unsupported", t["no_scenario"]
                pid = profile_id(staged)
                if pid:
                    res["note"] += f" {t['profile']}: {pid}"
            elif tag is None:
                res["status"] = "fail"  # not well-formed XML: the report carries the parser messages
            else:
                res["status"], res["note"] = "error", t["not_invoice"]
        elif not rep["accepted"]:
            res["status"] = "fail"
        elif any(m["level"] == "warning" for m in res["messages"]):
            res["status"] = "ok_warn"
        else:
            res["status"] = "ok"

    # ---------------------------------------------------------- annotations
    shown = 0
    for res in results:
        if res["note"] and res["status"] in ("error", "unsupported"):
            kind = "error" if res["status"] == "error" or fail_unsupported else "warning"
            annotate(kind, res["file"], "rechnungpasst", res["note"])
        for m in res["messages"]:
            if shown >= 50:
                break
            kind = "warning" if m["level"] == "warning" else "error"
            url = rule_url(m["code"])
            text = m["text"] + (f" ({t['rule_link']}: {url})" if url else "")
            annotate(kind, res["file"], m["code"] or "XML", text)
            shown += 1

    # ---------------------------------------------------------- summary
    n = len(results)
    passed = sum(r["status"] in ("ok", "ok_warn") for r in results)
    warnings = sum(1 for r in results for m in r["messages"] if m["level"] == "warning")
    failed_files = [r for r in results if r["status"] in ("fail", "error")
                    or (r["status"] == "unsupported" and fail_unsupported)]
    lines = [f"## {t['title']}", "",
             t["counts"].format(n=n, p=passed, f=len(failed_files), w=warnings), "",
             f"| {t['col_file']} | {t['col_result']} | {t['col_format']} | {t['col_notes']} |",
             "|---|---|---|---|"]
    for r in results:
        notes = []
        if r["note"]:
            notes.append(md(r["note"]))
        for m in r["messages"][:8]:
            url = rule_url(m["code"])
            code = f"[{m['code']}]({url})" if url else (f"`{m['code']}`" if m["code"] else "")
            notes.append(f"{code} {md(m['text'])}".strip())
        if len(r["messages"]) > 8:
            notes.append(t["more"].format(n=len(r["messages"]) - 8))
        lines.append(f"| `{md(r['file'])}` | {t[r['status']]} | {md(r['format'])} | {'<br>'.join(notes)} |")
    if missing:
        lines += ["", *[f"- {t['nothing'].format(pat=md(p))}" for p in missing]]
    lines += ["", t["rules"].format(v=env("RP_VALIDATOR_VERSION", "?"), c=env("RP_CONFIG_NAME", "?")),
              "", "---", t["footer"].format(site=SITE, ref=REF), ""]
    summary = "\n".join(lines)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(summary)
    else:
        print(summary)
    print(t["counts"].format(n=n, p=passed, f=len(failed_files), w=warnings))

    set_output("checked", n)
    set_output("passed", passed)
    set_output("failed", len(failed_files))
    set_output("warnings", warnings)
    set_output("report-dir", report_dir)
    shutil.rmtree(stage, ignore_errors=True)

    if fail_on == "never":
        return 0
    if failed_files or n == 0:
        return 1
    if fail_on == "warning" and warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
