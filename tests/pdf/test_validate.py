#!/usr/bin/env python3
"""Unit tests for `pdf/validate.py` (veraPDF wrapper).

The suite previously only reached the "jar missing" path, leaving the parser,
the process-failure handling and the CLI untested. Everything here is exercised
with a fake `java` executable, so no veraPDF install is required.
"""
import json
import os
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pdf"))

from _common import Checker  # noqa: E402

import validate as V  # noqa: E402

COMPLIANT = """<report>
  <validationReport isCompliant="true" profileName="PDF/A-2b">
    <details passedRules="12" failedRules="0"/>
  </validationReport>
</report>"""

NON_COMPLIANT = """<report>
  <validationReport isCompliant="false" profileName="PDF/A-2b">
    <details passedRules="10" failedRules="1"/>
    <rule status="failed" clause="6.1" testNumber="7" failedChecks="2">
      <description>  Font not embedded  </description>
    </rule>
    <rule status="passed" clause="6.2" testNumber="8" failedChecks="0"/>
  </validationReport>
</report>"""

NO_REPORT = "<report><other/></report>"
INVALID = "this is not xml"


_FAKE_SEQ = [0]


def fake_java(directory, payload, executable=True):
    # Unique name per call: a previous scenario may have left the same path
    # read-only (the non-executable case).
    _FAKE_SEQ[0] += 1
    path = os.path.join(directory, "fake-java-%d" % _FAKE_SEQ[0])
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\ncat <<'XML'\n%s\nXML\n" % payload)
    os.chmod(path, stat.S_IRWXU if executable else stat.S_IRUSR)
    return path


def main():
    c = Checker("validate_unit")
    work = tempfile.mkdtemp(prefix="wp_val_")
    jar = os.path.join(work, "verapdf.jar")
    open(jar, "wb").close()
    sample = os.path.join(work, "doc.pdf")
    open(sample, "wb").close()

    saved = (V.JAR, V.JAVA)
    try:
        # --- availability ---------------------------------------------------
        V.JAR = os.path.join(work, "missing.jar")
        c.check("available() is false without the jar", V.available() is False)
        try:
            V.validate(sample)
            c.check("validate() raises when unavailable", False)
        except FileNotFoundError as e:
            c.check("validate() raises when unavailable", "bootstrap" in str(e))

        V.JAR = jar
        V.JAVA = "java"
        c.check("available() accepts a bare java on PATH", isinstance(V.available(), bool))
        V.JAVA = os.path.join(work, "no-such-java")
        c.check("available() is false when JAVA is a missing path", V.available() is False)

        # --- parsing --------------------------------------------------------
        V.JAVA = fake_java(work, COMPLIANT)
        res = V.validate(sample, "2b")
        c.check("compliant report is parsed",
                res["compliant"] is True and res["passed_rules"] == 12
                and res["profile"] == "PDF/A-2b" and res["failed"] == [], str(res))

        V.JAVA = fake_java(work, NON_COMPLIANT)
        res = V.validate(sample, "2b")
        c.check("failed rules are collected",
                res["compliant"] is False and res["failed_rules"] == 1
                and len(res["failed"]) == 1
                and res["failed"][0]["clause"] == "6.1"
                and res["failed"][0]["checks"] == 2
                and res["failed"][0]["description"] == "Font not embedded", str(res))

        V.JAVA = fake_java(work, """<validationReport isCompliant="true">
          <details passedRules="many" failedRules="x"/>
          <rule status="failed" clause="9" testNumber="1" failedChecks="nan">
            <description>odd</description></rule>
        </validationReport>""")
        res = V.validate(sample)
        c.check("non-numeric rule counts fall back to zero",
                res["passed_rules"] == 0 and res["failed_rules"] == 0
                and res["failed"][0]["checks"] == 0, str(res))

        V.JAVA = fake_java(work, NO_REPORT)
        res = V.validate(sample)
        c.check("a report without validationReport yields unknown", res["compliant"] is None, str(res))

        # --- failure handling ----------------------------------------------
        V.JAVA = fake_java(work, INVALID)
        try:
            V.validate(sample)
            c.check("invalid veraPDF output raises", False)
        except RuntimeError as e:
            c.check("invalid veraPDF output raises", "invalid output" in str(e))

        V.JAVA = fake_java(work, COMPLIANT, executable=False)
        try:
            V.validate(sample)
            c.check("a non-executable java raises", False)
        except RuntimeError as e:
            c.check("a non-executable java raises", "failed to run" in str(e))

        # --- CLI ------------------------------------------------------------
        V.JAR = os.path.join(work, "missing.jar")
        c.check("CLI exits 2 without veraPDF", V.main([sample]) == 2)

        # The CLI prints "FAIL <file> ..." for a non-compliant document; capture
        # it so the suite log has no line that looks like a test failure.
        import io
        from contextlib import redirect_stdout

        V.JAR = jar
        V.JAVA = fake_java(work, COMPLIANT)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_ok = V.main([sample])
        c.check("CLI exits 0 for a compliant document", rc_ok == 0
                and buf.getvalue().startswith("PASS"), buf.getvalue()[:60])

        V.JAVA = fake_java(work, NON_COMPLIANT)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_bad = V.main([sample])
        c.check("CLI exits 1 and prints rule details for a non-compliant document",
                rc_bad == 1 and "6.1#7" in buf.getvalue(), buf.getvalue()[:80])

        buf = io.StringIO()
        with redirect_stdout(buf):
            V.main([sample, "--json"])
        payload = json.loads(buf.getvalue())
        c.check("CLI --json emits the report", payload["compliant"] is False
                and payload["failed"][0]["clause"] == "6.1", buf.getvalue()[:80])
    finally:
        V.JAR, V.JAVA = saved

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
