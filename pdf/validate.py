#!/usr/bin/env python3
"""Validate a PDF against a PDF/A profile with veraPDF.

Requires the CLI jar built by scripts/bootstrap-verapdf.sh (default
third_party/verapdf-cli.jar) and a JRE.

Usage:
  validate.py file.pdf [--flavour 2b|3b|1b] [--json]
Exit: 0 compliant, 1 not compliant, 2 verapdf unavailable.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
JAR = os.environ.get("WEBPRINT_VERAPDF", os.path.join(ROOT, "third_party", "verapdf-cli.jar"))
JAVA = os.environ.get("WEBPRINT_JAVA", "java")


def available():
    """veraPDF is usable only if both the CLI jar and a JRE are present."""
    if not os.path.exists(JAR):
        return False
    if os.path.sep in JAVA:
        return os.path.exists(JAVA)
    return shutil.which(JAVA) is not None


def validate(pdf_path, flavour="2b"):
    if not available():
        raise FileNotFoundError(f"veraPDF jar not found at {JAR}; run scripts/bootstrap-verapdf.sh")
    fd, xml_path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    try:
        with open(xml_path, "wb") as out:
            try:
                subprocess.run([JAVA, "-jar", JAR, "--format", "xml",
                                "--flavour", flavour, "--", pdf_path],
                               stdout=out, stderr=subprocess.DEVNULL,
                               timeout=600, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise RuntimeError(f"veraPDF failed to run: {exc}") from None
        try:
            root = ET.parse(xml_path).getroot()
        except ET.ParseError as exc:
            raise RuntimeError(f"veraPDF produced invalid output: {exc}") from None
    finally:
        os.remove(xml_path)

    report = next((e for e in root.iter() if e.tag == "validationReport"), None)
    result = {"compliant": None, "profile": None, "passed_rules": 0,
              "failed_rules": 0, "failed": []}
    if report is None:
        return result
    result["compliant"] = report.get("isCompliant") == "true"
    result["profile"] = report.get("profileName")
    det = next((e for e in report.iter() if e.tag == "details"), None)
    def _int(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    if det is not None:
        result["passed_rules"] = _int(det.get("passedRules", 0))
        result["failed_rules"] = _int(det.get("failedRules", 0))
    for rule in report.iter("rule"):
        if rule.get("status") != "failed":
            continue
        desc = rule.findtext("description") or ""
        result["failed"].append({"clause": rule.get("clause"),
                                 "test": rule.get("testNumber"),
                                 "checks": _int(rule.get("failedChecks", 0)),
                                 "description": desc.strip()[:160]})
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(prog="webprint-validate")
    ap.add_argument("input")
    ap.add_argument("--flavour", default="2b", choices=["1b", "2b", "3b"])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if not available():
        print(f"veraPDF unavailable ({JAR}); run scripts/bootstrap-verapdf.sh", file=sys.stderr)
        return 2
    res = validate(args.input, args.flavour)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        tag = "PASS" if res["compliant"] else "FAIL"
        print(f"{tag} {args.input} {args.flavour} "
              f"({res['passed_rules']} rules passed, {res['failed_rules']} failed)")
        for f in res["failed"]:
            print(f"  - {f['clause']}#{f['test']} ({f['checks']} checks): {f['description']}")
    return 0 if res["compliant"] else 1


if __name__ == "__main__":
    sys.exit(main())
