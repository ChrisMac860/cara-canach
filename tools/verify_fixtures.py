"""
Re-runs every fixture in fixtures/manifest.json through the reference parsers
(C:\\Users\\User\\Desktop\\DadWork\\scripts\\statements.py) and diffs the result
against fixtures/expected/<name>.json.

This is the tool the coordinator and the TypeScript port (Agent C) use to
check that a fixture still parses cleanly and that nothing has drifted from
the golden output.

Exit code 0  -> every fixture matches expected output, zero reconcile problems.
Exit code 1  -> at least one mismatch or reconcile problem.

Usage:
    python verify_fixtures.py [--verbose]
"""
from __future__ import annotations

import json
import os
import sys

SCRIPTS_DIR = r"C:\Users\User\Desktop\DadWork\scripts"
sys.path.insert(0, SCRIPTS_DIR)
import statements as ref  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES_DIR = os.path.normpath(os.path.join(HERE, "..", "fixtures"))


def serialise(parsed: dict, problems: list) -> dict:
    printed_raw = parsed["printed"]
    printed = {}
    for k, v in printed_raw.items():
        printed[k] = round(v, 2) if isinstance(v, (int, float)) else v
    rows = []
    for r in parsed["rows"]:
        rows.append({
            "account": r["Account"],
            "dateISO": r["Date"].isoformat(),
            "description": r["Description"],
            "moneyIn": round(r["Money In"], 2),
            "moneyOut": round(r["Money Out"], 2),
            "balance": round(r["Balance"], 2),
            "amount": round(r["Amount"], 2),
        })
    return {
        "file": parsed["file"],
        "account": parsed["account"],
        "acct_no": parsed["acct_no"],
        "printed": printed,
        "rows": rows,
        "reconcileProblems": problems,
    }


def diff_dicts(actual: dict, expected: dict, path: str = "") -> list:
    problems = []
    # only compare keys present in `expected` other than balanceCorrections
    # (that key is captured from the generator's stdout log, not reproduced
    # here, since verify only needs to prove re-parsing is still faithful).
    keys = [k for k in expected if k != "balanceCorrections"]
    for k in keys:
        p = f"{path}.{k}" if path else k
        if k not in actual:
            problems.append(f"missing key {p}")
            continue
        av, ev = actual[k], expected[k]
        if isinstance(ev, dict):
            problems += diff_dicts(av, ev, p)
        elif isinstance(ev, list):
            if len(av) != len(ev):
                problems.append(f"{p}: length {len(av)} != expected {len(ev)}")
            else:
                for i, (a_item, e_item) in enumerate(zip(av, ev)):
                    if isinstance(e_item, dict):
                        problems += diff_dicts(a_item, e_item, f"{p}[{i}]")
                    elif a_item != e_item:
                        problems.append(f"{p}[{i}]: {a_item!r} != expected {e_item!r}")
        else:
            if isinstance(ev, float) or isinstance(av, float):
                if round(float(av), 2) != round(float(ev), 2):
                    problems.append(f"{p}: {av!r} != expected {ev!r}")
            elif av != ev:
                problems.append(f"{p}: {av!r} != expected {ev!r}")
    return problems


def main():
    verbose = "--verbose" in sys.argv
    manifest_path = os.path.join(FIXTURES_DIR, "manifest.json")
    if not os.path.exists(manifest_path):
        print(f"No manifest found at {manifest_path}. Run make_fixtures.py first.")
        return 1

    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)

    total_problems = 0
    for entry in manifest:
        pdf_path = os.path.join(FIXTURES_DIR, entry["pdf"])
        expected_path = os.path.join(FIXTURES_DIR, entry["expected"])
        bank = entry["bank"]

        if not os.path.exists(pdf_path):
            print(f"[MISSING PDF] {entry['pdf']}")
            total_problems += 1
            continue
        if not os.path.exists(expected_path):
            print(f"[MISSING EXPECTED] {entry['expected']}")
            total_problems += 1
            continue

        with open(expected_path, encoding="utf-8") as fh:
            expected = json.load(fh)

        try:
            if bank == "danske":
                parsed = ref.parse_danske_pdf(pdf_path)
            else:
                parsed = ref.parse_pdf(pdf_path)
        except Exception as e:  # noqa: BLE001
            print(f"[PARSE ERROR] {entry['pdf']}: {e}")
            total_problems += 1
            continue

        problems = ref.reconcile(parsed)
        actual = serialise(parsed, problems)

        row_diffs = diff_dicts(actual, expected)
        reconcile_ok = not problems

        if not row_diffs and reconcile_ok:
            print(f"[OK] {entry['pdf']}  ({len(actual['rows'])} rows, 0 reconcile problems)")
            if verbose:
                for q in entry.get("quirks", []):
                    print(f"       - {q}")
        else:
            print(f"[FAIL] {entry['pdf']}")
            for pr in problems:
                print(f"    reconcile problem: {pr}")
            for d in row_diffs:
                print(f"    diff: {d}")
            total_problems += 1

    print()
    if total_problems:
        print(f"FAILED: {total_problems} fixture(s) with problems.")
        return 1
    print(f"OK: all {len(manifest)} fixtures match expected output, zero reconcile problems.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
