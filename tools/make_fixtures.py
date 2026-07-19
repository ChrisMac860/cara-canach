"""
Synthetic bank-statement PDF fixture generator for Cara Canach.

Generates SYNTHETIC Santander UK and Danske Bank (NI) statement PDFs whose
pypdf-extracted text has the same landmark strings / row shapes the reference
parsers (C:\\Users\\User\\Desktop\\DadWork\\scripts\\statements.py) key on, then
runs those reference parsers on the generated PDFs and captures their output
as golden expected-output JSON.

NO REAL STATEMENT DATA. All names, account numbers, addresses, and amounts
below are invented for testing purposes only.

Usage:
    pip install --user fpdf2
    python make_fixtures.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
from datetime import date, timedelta

from fpdf import FPDF

# ----------------------------------------------------------------------------
# Import the reference parser (the ground truth these fixtures must satisfy)
# ----------------------------------------------------------------------------
SCRIPTS_DIR = r"C:\Users\User\Desktop\DadWork\scripts"
sys.path.insert(0, SCRIPTS_DIR)
import statements as ref  # noqa: E402  (parse_pdf, parse_danske_pdf, reconcile, signature)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES_DIR = os.path.normpath(os.path.join(HERE, "..", "fixtures"))
EXPECTED_DIR = os.path.join(FIXTURES_DIR, "expected")

MONTHS_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_FULL = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


def ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def santander_date(d: date) -> str:
    return f"{ordinal(d.day)} {MONTHS_ABBR[d.month - 1]}"


def fmt(x: float) -> str:
    """2dp, comma-thousands, always positive (sign handled separately)."""
    return f"{abs(x):,.2f}"


# ----------------------------------------------------------------------------
# Minimal page-break-aware PDF line writer (visual layout is irrelevant -
# what matters is that pypdf extracts the landmark strings / row text).
# ----------------------------------------------------------------------------
class LinePdf:
    def __init__(self, page_format=(105, 160)):  # small custom page -> forces
        self.pdf = FPDF(format=page_format, unit="mm")  # real pagination with
        self.pdf.set_auto_page_break(False)              # modest row counts
        self.pdf.set_margins(6, 6, 6)
        self.pdf.add_page()
        self.pdf.set_font("helvetica", size=7.5)
        self.line_h = 4.2
        self.page_h = page_format[1]
        self.bottom_margin = 8

    def line(self, text: str):
        if self.pdf.get_y() + self.line_h > self.page_h - self.bottom_margin:
            self.pdf.add_page()
        self.pdf.cell(0, self.line_h, text, new_x="LMARGIN", new_y="NEXT")

    def blank(self, n=1):
        for _ in range(n):
            self.line("")

    def save(self, path: str):
        self.pdf.output(path)


# ----------------------------------------------------------------------------
# Santander builder
# ----------------------------------------------------------------------------
class SantanderStatement:
    """Accumulates transactions + running balance, then renders a PDF whose
    extracted text matches the shapes parse_pdf() keys on."""

    def __init__(self, *, product: str, holder: str, account_no: str, sort_code: str,
                 statement_no: str, period_start: date, period_end: date,
                 opening_balance: float):
        self.product = product  # "Current" or "Saver"
        self.holder = holder
        self.account_no = account_no
        self.sort_code = sort_code
        self.statement_no = statement_no
        self.period_start = period_start
        self.period_end = period_end
        self.opening_balance = opening_balance
        self.balance = opening_balance
        self.rows = []  # (date, desc, amount, direction)
        self.total_in = 0.0
        self.total_out = 0.0

    def add(self, d: date, desc: str, amount: float, direction: str):
        assert direction in ("in", "out")
        # Real statements always list rows oldest-to-newest, and parse_pdf's
        # year-rollover heuristic (month decreases -> assume next year) relies
        # on that. Adding rows out of order would silently produce a bogus
        # rolled-over year in the fixture, so fail loudly instead.
        if self.rows and d < self.rows[-1][0]:
            raise ValueError(
                f"{self.account_no}: rows must be added in chronological order "
                f"({d} is before previous row {self.rows[-1][0]})")
        amount = round(amount, 2)
        if direction == "in":
            self.balance = round(self.balance + amount, 2)
            self.total_in = round(self.total_in + amount, 2)
        else:
            self.balance = round(self.balance - amount, 2)
            self.total_out = round(self.total_out + amount, 2)
        self.rows.append((d, desc, amount, direction))
        return self.balance

    def render(self, path: str):
        p = LinePdf()
        p.line(f"MR/MRS {self.holder}")
        p.line("12 SAMPLE STREET")
        p.line("DEMOTOWN")
        p.line("EX1 2XX")
        p.blank()
        if self.product == "Current":
            p.line("Everyday Current Account")
        else:
            p.line("EVERYDAY SAVER")
            p.line("STATEMENT")
        p.blank()
        p.line(f"Account name {self.holder}")
        p.line(f"Account number: {self.account_no} Sort Code: {self.sort_code} "
               f"Statement number: {self.statement_no}")
        p.blank()
        p.line(f"Your transactions {ordinal(self.period_start.day)} "
               f"{MONTHS_ABBR[self.period_start.month - 1]} {self.period_start.year} to "
               f"{ordinal(self.period_end.day)} {MONTHS_ABBR[self.period_end.month - 1]} "
               f"{self.period_end.year}")
        p.line("Date Description Money in Money out Balance")
        p.line(f"{santander_date(self.period_start)} Balance brought forward from "
               f"previous statement {fmt(self.opening_balance)}")
        # recompute running balance for rendering (need per-row balance, not final)
        running = self.opening_balance
        for d, desc, amount, direction in self.rows:
            running = round(running + amount, 2) if direction == "in" else round(running - amount, 2)
            # Reference-parser edge case discovered while building these
            # fixtures: parse_pdf() finds the description/amount boundary via
            # `chunk.rfind(amount_str)`. If the formatted balance happens to
            # END with the formatted amount as a literal substring (e.g.
            # amount "120.00", balance "3,120.00"), rfind matches the
            # occurrence INSIDE the balance instead of the true standalone
            # amount token, corrupting the description (amount/balance/money
            # in-out stay correct - only the description text is affected).
            # Fixtures must dodge this coincidence to stay useful as clean
            # ground truth; nudge the amount if it fires.
            if fmt(running) != fmt(amount) and fmt(running).endswith(fmt(amount)):
                raise ValueError(
                    f"{self.account_no} {d}: amount {fmt(amount)} is a trailing "
                    f"substring of balance {fmt(running)} - this triggers a "
                    f"parse_pdf() description-boundary bug (rfind matches inside "
                    f"the balance). Change the amount/opening balance to dodge it.")
            p.line(f"{santander_date(d)} {desc} {fmt(amount)} {fmt(running)}")
        p.line(f"{santander_date(self.period_end)} Balance carried forward to next "
               f"statement: {fmt(self.balance)}")
        p.blank()
        p.line(f"Total money in: {fmt(self.total_in)}")
        p.line(f"Total money out: -{fmt(self.total_out)}")
        p.blank()
        p.line("Credit interest rate: No credit interest is paid on this account.")
        p.save(path)


# ----------------------------------------------------------------------------
# Danske builder
# ----------------------------------------------------------------------------
class DanskeStatement:
    """Accumulates raw ROW TEXT directly (each row shape is chosen explicitly
    to hit a particular parser code path), tracking the running signed balance
    so the open/close reconcile."""

    def __init__(self, *, holder: str, account_sort: str, account_no: str,
                 statement_no: str, period_start: date, period_end: date,
                 opening_date: date, opening_balance: float,
                 closing_date: date):
        self.holder = holder
        self.account_sort = account_sort
        self.account_no = account_no
        self.statement_no = statement_no
        self.period_start = period_start
        self.period_end = period_end
        self.opening_date = opening_date
        self.opening_balance = opening_balance
        self.closing_date = closing_date
        self.balance = opening_balance
        self.row_texts = []

    def _dt(self, d: date) -> str:
        return f"{d.day:02d}.{d.month:02d}"

    def _balsign(self):
        return "+" if self.balance >= 0 else "-"

    def add_normal(self, d: date, desc: str, amount: float, direction: str, trailing: str = ""):
        sign = "+" if direction == "in" else "-"
        self.balance = round(self.balance + (amount if direction == "in" else -amount), 2)
        text = (f"{self._dt(d)}{self._dt(d)}{desc} {fmt(amount)}{sign} "
                f"{fmt(self.balance)}{self._balsign()}{trailing}")
        self.row_texts.append(text)

    def add_ref_credit(self, d: date, refdigits: str, amount: float, desc: str):
        self.balance = round(self.balance + amount, 2)
        text = (f"{self._dt(d)}{self._dt(d)}{refdigits} {fmt(amount)}+ "
                f"{fmt(self.balance)}{self._balsign()}{desc}")
        self.row_texts.append(text)

    def add_glued_trap(self, d: date, desc_base: str, stray_digit: str,
                        true_amount: float, direction: str, trailing: str = ""):
        """Description ends in a digit that glues onto the amount in the
        extracted text (no space), e.g. 'DEMO SHOP 1' + '100.00' -> '1100.00'.
        The reference parser must recover true_amount via the balance delta."""
        sign = "+" if direction == "in" else "-"
        self.balance = round(self.balance + (true_amount if direction == "in" else -true_amount), 2)
        glued_amount_str = f"{stray_digit}{fmt(true_amount)}"
        text = (f"{self._dt(d)}{self._dt(d)}{desc_base} {glued_amount_str}{sign} "
                f"{fmt(self.balance)}{self._balsign()}{trailing}")
        self.row_texts.append(text)

    def add_dbchq(self, d: date, payee: str, amount: float):
        self.balance = round(self.balance + amount, 2)
        text = (f"{self._dt(d)}{self._dt(d)}{payee} DBchq{fmt(amount)}+ "
                f"{fmt(self.balance)}{self._balsign()}")
        self.row_texts.append(text)

    def add_glyph(self, d: date, desc: str, amount: float, direction: str, trailing: str = ""):
        sign = "+" if direction == "in" else "-"
        self.balance = round(self.balance + (amount if direction == "in" else -amount), 2)
        text = (f"{self._dt(d)}{self._dt(d)}{desc} )))) {fmt(amount)}{sign} "
                f"{fmt(self.balance)}{self._balsign()}{trailing}")
        self.row_texts.append(text)

    def add_tpp(self, d: date, provider: str, amount: float, direction: str):
        sign = "+" if direction == "in" else "-"
        self.balance = round(self.balance + (amount if direction == "in" else -amount), 2)
        text = (f"{self._dt(d)}{self._dt(d)}{provider}{fmt(amount)}{sign} "
                f"{fmt(self.balance)}{self._balsign()}"
                f"TPP App name: {provider}TPP Legal name: {provider}")
        self.row_texts.append(text)

    def render(self, path: str):
        p = LinePdf()
        p.line(f"MR/MRS {self.holder}")
        p.line("12 SAMPLE STREET")
        p.line("DEMOTOWN")
        p.line("EX1 2XX")
        p.blank()
        p.line(f"Account number: {self.account_sort} {self.account_no}")
        p.line("Account currency: pounds sterling")
        p.blank()
        p.line(f"Danske Choice - Statement number {self.statement_no}")
        p.line(f"Period this statement relates to: {self.period_start.day} "
               f"{MONTHS_FULL[self.period_start.month - 1]} {self.period_start.year} to "
               f"{self.period_end.day} {MONTHS_FULL[self.period_end.month - 1]} "
               f"{self.period_end.year}")
        p.line("Entry date Value date Credited Debited +- Credit balance Debit balance +-")
        open_sign = "+" if self.opening_balance >= 0 else "-"
        p.line(f"Balance as at date of previous statement: {self.opening_date.day} "
               f"{MONTHS_FULL[self.opening_date.month - 1]} {self.opening_date.year}"
               f"{fmt(self.opening_balance)}{open_sign}")
        for text in self.row_texts:
            p.line(text)
        close_sign = "+" if self.balance >= 0 else "-"
        p.line(f"Balance as at {self.closing_date.day} "
               f"{MONTHS_FULL[self.closing_date.month - 1]} {self.closing_date.year}: "
               f"{fmt(self.balance)} {close_sign}")
        p.blank()
        p.line("Arranged overdraft interest rates: 26.450% per annum")
        p.save(path)


# ----------------------------------------------------------------------------
# Golden-output capture
# ----------------------------------------------------------------------------
_CORRECTION_RE = re.compile(
    r"note: (\S+) (\d{2})\.(\d{2}) amount corrected ([\d.]+) -> ([\d.]+) "
    r"via balance delta \(desc=(.*?)\)")
_MISMATCH_RE = re.compile(r"!! DANSKE SIGN MISMATCH")


def parse_and_capture(pdf_path: str, bank: str):
    """Run the reference parser, capturing stdout so we can surface the
    parser's own balance-correction log lines into the golden JSON."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if bank == "danske":
            parsed = ref.parse_danske_pdf(pdf_path)
        else:
            parsed = ref.parse_pdf(pdf_path)
        problems = ref.reconcile(parsed)
    log = buf.getvalue()
    corrections = []
    for m in _CORRECTION_RE.finditer(log):
        corrections.append({
            "file": m.group(1),
            "day": int(m.group(2)),
            "month": int(m.group(3)),
            "correctedFrom": round(float(m.group(4)), 2),
            "correctedTo": round(float(m.group(5)), 2),
            "description": m.group(6),
        })
    sign_mismatches = len(_MISMATCH_RE.findall(log))
    return parsed, problems, corrections, sign_mismatches, log


def serialise(parsed: dict, problems: list, corrections: list) -> dict:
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
    out = {
        "file": parsed["file"],
        "account": parsed["account"],
        "acct_no": parsed["acct_no"],
        "printed": printed,
        "rows": rows,
        "reconcileProblems": problems,
    }
    if corrections:
        out["balanceCorrections"] = corrections
    return out


def write_json(path: str, data: dict):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")


MANIFEST = []


def build_fixture(name: str, bank: str, quirks: list, build_fn):
    pdf_path = os.path.join(FIXTURES_DIR, f"{name}.pdf")
    build_fn(pdf_path)
    parsed, problems, corrections, mismatches, log = parse_and_capture(pdf_path, bank)
    status = "OK" if not problems else "RECONCILE PROBLEMS"
    print(f"[{status}] {name}: {len(parsed['rows'])} rows"
          + (f", {len(corrections)} balance correction(s)" if corrections else "")
          + (f", {mismatches} sign mismatch(es)" if mismatches else ""))
    if problems:
        for pr in problems:
            print(f"    ! {pr}")
        raise SystemExit(f"Fixture {name} failed to reconcile - fix the generator.")
    if mismatches:
        raise SystemExit(f"Fixture {name} triggered a Danske sign mismatch - fix the generator.")
    expected = serialise(parsed, problems, corrections)
    write_json(os.path.join(EXPECTED_DIR, f"{name}.json"), expected)
    MANIFEST.append({
        "pdf": f"{name}.pdf",
        "expected": f"expected/{name}.json",
        "bank": bank,
        "quirks": quirks,
    })
    return parsed, corrections


# ----------------------------------------------------------------------------
# Fixture definitions
# ----------------------------------------------------------------------------
def fx_santander_current_plain(path: str):
    s = SantanderStatement(
        product="Current", holder="ANNA EXAMPLE", account_no="10000001",
        sort_code="00-00-00", statement_no="08/2025",
        period_start=date(2025, 7, 28), period_end=date(2025, 8, 27),
        opening_balance=1500.00,
    )
    s.add(date(2025, 7, 29), "FASTER PAYMENTS RECEIPT REF.RENT001 FROM DEMO TENANT LTD", 650.00, "in")
    s.add(date(2025, 7, 30), "BILL PAYMENT TO EXAMPLE COUNCIL RATES REFERENCE RATES, MANDATE NO00099", 210.40, "out")
    s.add(date(2025, 8, 1), "DIRECT DEBIT PAYMENT TO EXAMPLE UTILITIES CO REF 000000000099887766, MANDATE NO0011", 88.20, "out")
    s.add(date(2025, 8, 2), "STANDING ORDER VIA FASTER PAYMENT TO SAMPLE LANDLORD REFERENCE FLAT RENT, MANDATE NO 0044", 425.00, "out")
    s.add(date(2025, 8, 5), "CARD PAYMENT TO DEMO GROCERY STORE ON 04-08-2025", 62.15, "out")
    s.add(date(2025, 8, 6), "CARD PAYMENT TO SAMPLE GARAGE FUEL ON 05-08-2025", 71.30, "out")
    s.add(date(2025, 8, 9), "CASH WITHDRAWAL AT DEMO ATM DEMO SQUARE, DEMOTOWN,40.00 GBP , ON 09-08-2025", 40.00, "out")
    s.add(date(2025, 8, 12), "BANK GIRO CREDIT REF BT600EX SAMPLE TENANT, 000000001234567", 300.00, "in")
    s.add(date(2025, 8, 15), "transfer", 250.00, "in")
    s.add(date(2025, 8, 18), "TRANSFER TO EXAMPLE SAVINGS ACCOUNT", 500.00, "out")
    s.add(date(2025, 8, 20), "CHEQUE DEPOSIT", 180.75, "in")
    s.add(date(2025, 8, 22), "CHEQUE PAID IN AT DEMOTOWN 12 XY", 64.10, "in")
    s.add(date(2025, 8, 25), "DIRECT DEBIT PAYMENT TO DEMO FARM SUPPLIES REF 000000000011223344, MANDATE NO0022", 315.60, "out")
    s.render(path)


def fx_santander_current_year_rollover(path: str):
    s = SantanderStatement(
        product="Current", holder="ANNA EXAMPLE", account_no="10000001",
        sort_code="00-00-00", statement_no="12/2025",
        period_start=date(2025, 12, 28), period_end=date(2026, 1, 27),
        opening_balance=2100.00,
    )
    s.add(date(2025, 12, 29), "CARD PAYMENT TO DEMO GROCERY STORE ON 28-12-2025", 54.20, "out")
    s.add(date(2025, 12, 31), "DIRECT DEBIT PAYMENT TO EXAMPLE UTILITIES CO REF 000000000099887766, MANDATE NO0011", 90.00, "out")
    s.add(date(2026, 1, 2), "FASTER PAYMENTS RECEIPT REF.RENT001 FROM DEMO TENANT LTD", 650.00, "in")
    s.add(date(2026, 1, 5), "CARD PAYMENT TO SAMPLE GARAGE FUEL ON 04-01-2026", 66.45, "out")
    s.add(date(2026, 1, 12), "BILL PAYMENT TO EXAMPLE COUNCIL RATES REFERENCE RATES, MANDATE NO00099", 210.40, "out")
    s.add(date(2026, 1, 20), "BANK GIRO CREDIT REF BT600EX SAMPLE TENANT, 000000001234567", 300.00, "in")
    s.add(date(2026, 1, 25), "DIRECT DEBIT PAYMENT TO DEMO FARM SUPPLIES REF 000000000011223344, MANDATE NO0022", 180.00, "out")
    s.render(path)


def fx_santander_current_multipage(path: str):
    s = SantanderStatement(
        product="Current", holder="ANNA EXAMPLE", account_no="10000001",
        sort_code="00-00-00", statement_no="09/2025",
        period_start=date(2025, 8, 28), period_end=date(2025, 9, 27),
        opening_balance=2841.53,
    )
    payees_out = ["DEMO GROCERY STORE", "SAMPLE GARAGE FUEL", "EXAMPLE HARDWARE MERCHANT",
                  "SAMPLE TRACTOR PARTS", "DEMO ACCOUNTANCY FEES", "EXAMPLE INSURANCE CO"]
    span_days = (date(2025, 9, 27) - date(2025, 8, 28)).days  # calendar-correct
    # one row per calendar day, strictly increasing - never wrap back to an
    # earlier day, or the parser's Dec->Jan year-rollover heuristic (month
    # decreases -> assume next year) would misfire on a same-year statement.
    for i in range(span_days):
        d = date(2025, 8, 28) + timedelta(days=1 + i)
        if i % 5 == 0:
            s.add(d, f"FASTER PAYMENTS RECEIPT REF.INV{100+i} FROM DEMO CUSTOMER {i}", 133.65 + i * 1.7, "in")
        elif i % 7 == 0:
            s.add(d, f"BANK GIRO CREDIT REF BT600EX SAMPLE PAYER {i}, 00000000{1000+i}", 82.35 + i * 1.3, "in")
        else:
            payee = payees_out[i % len(payees_out)]
            # Santander card-payment rows use a numeric "ON DD-MM-YYYY" date
            # suffix (not an ordinal month name) - using an ordinal date here
            # would collide with the parser's own row-boundary regex, which
            # scans for ANY "<ordinal> <Mon>" occurrence in the body text.
            s.add(d, f"CARD PAYMENT TO {payee} ON {d.day:02d}-{d.month:02d}-{d.year}",
                  15.00 + (i % 9) * 3.1, "out")
    s.render(path)


def fx_santander_saver_plain(path: str):
    s = SantanderStatement(
        product="Saver", holder="ANNA EXAMPLE", account_no="20000002",
        sort_code="00-00-00", statement_no="04/2026",
        period_start=date(2025, 4, 7), period_end=date(2026, 4, 6),
        opening_balance=4816.09,
    )
    rent_dates = [date(2025, 4, 23), date(2025, 5, 23), date(2025, 6, 23),
                  date(2025, 7, 23), date(2025, 8, 26), date(2025, 9, 23),
                  date(2025, 10, 23), date(2025, 11, 24), date(2025, 12, 23),
                  date(2026, 1, 23), date(2026, 2, 23), date(2026, 3, 23)]
    # Build the full row list first and sort chronologically - real statements
    # are always oldest-to-newest, and SantanderStatement.add() enforces that
    # (see its chronological-order guard) since the parser's year-rollover
    # heuristic depends on it.
    entries = [(d, "FASTER PAYMENTS RECEIPT REF.6DDEMORD FROM SAMPLE TENANT LTD", 551.25, "in")
               for d in rent_dates]
    entries += [
        (date(2025, 5, 25), "TRANSFER TO EVERYDAY CURRENT ACCOUNT", 2000.00, "out"),
        (date(2025, 9, 3), "TRANSFER TO EVERYDAY CURRENT ACCOUNT", 900.00, "out"),
        (date(2026, 2, 25), "CHEQUE DEPOSIT", 300.00, "in"),
        (date(2026, 3, 3), "INTEREST PAID AFTER TAX", 13.71, "in"),
    ]
    for d, desc, amount, direction in sorted(entries, key=lambda e: e[0]):
        s.add(d, desc, amount, direction)
    s.render(path)


def fx_danske_plain(path: str):
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="101", period_start=date(2026, 3, 1), period_end=date(2026, 3, 31),
        opening_date=date(2026, 2, 28), opening_balance=1800.00,
        closing_date=date(2026, 3, 31),
    )
    s.add_normal(date(2026, 3, 2), "Demo Web Payment", 25.00, "out", trailing="**********445566")
    s.add_normal(date(2026, 3, 5), "Sample ATM Notemachine", 100.00, "out", trailing="**********445566")
    s.add_ref_credit(date(2026, 3, 9), "281019273", 220.50, "EXAMPLE COUNCIL RATES REBATE")
    s.add_normal(date(2026, 3, 12), "Demo Insurance Co", 64.30, "out", trailing="**********445566")
    s.add_normal(date(2026, 3, 18), "Sample Fuel Station", 55.10, "out", trailing="**********445566")
    s.add_normal(date(2026, 3, 24), "Example Farm Supplies", 310.00, "out", trailing="**********445566")
    s.add_ref_credit(date(2026, 3, 29), "281099441", 480.00, "SAMPLE TENANT RENT")
    s.render(path)


def fx_danske_glued_digit_trap(path: str):
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="102", period_start=date(2026, 4, 1), period_end=date(2026, 4, 30),
        opening_date=date(2026, 3, 31), opening_balance=2200.00,
        closing_date=date(2026, 4, 30),
    )
    s.add_normal(date(2026, 4, 3), "Sample Powerwashers", 60.00, "out", trailing="**********445566")
    # The glued-digit trap: "DEMO SHOP 1" (store/till number "1" ends the
    # description) directly abutting "100.00" reads as "1100.00" in the
    # extracted text. True amount is 100.00 - the parser must recover it via
    # the balance delta and re-attach the stray "1" to the description.
    s.add_glued_trap(date(2026, 4, 8), "DEMO SHOP", "1", 100.00, "out",
                      trailing="**********445566")
    s.add_normal(date(2026, 4, 15), "Example Grocery Store", 42.80, "out", trailing="**********445566")
    # A second trap with a different stray digit / amount shape, to prove the
    # correction logic isn't a one-off fluke.
    s.add_glued_trap(date(2026, 4, 22), "DEMO GARAGE FORECOURT", "2", 45.00, "out",
                      trailing="**********445566")
    s.add_ref_credit(date(2026, 4, 27), "281044552", 500.00, "SAMPLE TENANT RENT")
    s.render(path)


def fx_danske_quirks(path: str):
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="103", period_start=date(2026, 5, 1), period_end=date(2026, 5, 31),
        opening_date=date(2026, 4, 30), opening_balance=3000.00,
        closing_date=date(2026, 5, 31),
    )
    # contactless glyph run
    s.add_glyph(date(2026, 5, 2), "Demo Contactless Shop", 12.40, "out",
                trailing="**********445566")
    # DBchq cheque credit
    s.add_dbchq(date(2026, 5, 5), "SAMPLE CHEQUE PAYER", 900.00)
    # TPP boilerplate (open banking payment provider)
    s.add_tpp(date(2026, 5, 9), "Demo Open Banking Ltd", 150.00, "out")
    # masked card token + archive ref format 1: 0T012345-678901
    s.add_normal(date(2026, 5, 12), "Example Hardware Merchant", 88.00, "out",
                  trailing="**********4455660T012345-678901")
    # archive ref format 2: E012345 -678901
    s.add_normal(date(2026, 5, 16), "Sample Vet Supplies", 33.50, "out",
                  trailing="**********445566E012345 -678901")
    # archive ref format 3: UN01234 -567890
    s.add_normal(date(2026, 5, 20), "Demo Farm Machinery Hire", 210.00, "out",
                  trailing="**********445566UN01234 -567890")
    # a ref-credit row alongside the other quirks for realism
    s.add_ref_credit(date(2026, 5, 25), "281077663", 200.00, "EXAMPLE GRANT PAYMENT")
    s.render(path)


def fx_danske_overlap_a(path: str):
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="104", period_start=date(2026, 6, 1), period_end=date(2026, 6, 30),
        opening_date=date(2026, 5, 31), opening_balance=2500.00,
        closing_date=date(2026, 6, 30),
    )
    s.add_normal(date(2026, 6, 4), "Demo Web Payment", 40.00, "out", trailing="**********445566")
    s.add_normal(date(2026, 6, 15), "Sample Fuel Station", 58.20, "out", trailing="**********445566")
    # shared/overlapping transaction, identical in statement B's opening rows
    s.add_normal(date(2026, 6, 27), "Example Overlap Payee", 75.00, "out", trailing="**********445566")
    s.render(path)


def fx_danske_overlap_b(path: str):
    # Statement B's period starts before A's closing date - the 27 June
    # "Example Overlap Payee" transaction is visible in both statements
    # (same account/date/description/amount/balance), exercising load_all's
    # de-dupe key.
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="105", period_start=date(2026, 6, 25), period_end=date(2026, 7, 25),
        opening_date=date(2026, 6, 26), opening_balance=2401.80,
        closing_date=date(2026, 7, 25),
    )
    s.add_normal(date(2026, 6, 27), "Example Overlap Payee", 75.00, "out", trailing="**********445566")
    s.add_normal(date(2026, 7, 3), "Demo Grocery Store", 51.10, "out", trailing="**********445566")
    s.add_ref_credit(date(2026, 7, 14), "281088771", 400.00, "SAMPLE TENANT RENT")
    s.render(path)


def fx_danske_overdrawn(path: str):
    s = DanskeStatement(
        holder="ANNA EXAMPLE", account_sort="000000", account_no="10203040",
        statement_no="106", period_start=date(2026, 8, 1), period_end=date(2026, 8, 31),
        opening_date=date(2026, 7, 31), opening_balance=300.00,
        closing_date=date(2026, 8, 31),
    )
    s.add_normal(date(2026, 8, 3), "Demo Grocery Store", 45.00, "out", trailing="**********445566")
    # this debit pushes the account into overdraft -> balance goes negative
    s.add_normal(date(2026, 8, 10), "Example Farm Machinery Hire", 400.00, "out",
                  trailing="**********445566")
    s.add_normal(date(2026, 8, 18), "Sample Fuel Station", 60.00, "out",
                  trailing="**********445566")
    # recovers back into credit
    s.add_ref_credit(date(2026, 8, 26), "281099001", 700.00, "SAMPLE TENANT RENT")
    s.render(path)


FIXTURES = [
    ("santander_current_01_plain", "santander",
     ["plain month", "card payment", "direct debit", "standing order",
      "faster payment receipt", "bank giro credit", "transfer", "cheque deposit",
      "cash withdrawal"],
     fx_santander_current_plain),
    ("santander_current_02_year_rollover", "santander",
     ["Dec->Jan period", "year rollover mid-statement"],
     fx_santander_current_year_rollover),
    ("santander_current_03_multipage", "santander",
     ["multi-page (30 rows, one per calendar day, small page format forces pagination)",
      "faster payment receipt", "bank giro credit", "card payment"],
     fx_santander_current_multipage),
    ("santander_saver_01_plain", "santander",
     ["SAVER product name", "rental-style recurring credits", "12-month period",
      "transfer to current account", "interest"],
     fx_santander_saver_plain),
    ("danske_01_plain", "danske",
     ["plain month", "normal debit rows", "ref-before-amount credit rows"],
     fx_danske_plain),
    ("danske_02_glued_digit_trap", "danske",
     ["glued-digit trap (description-ending digit glues onto amount)",
      "balance-delta correction", "two independent traps in one statement"],
     fx_danske_glued_digit_trap),
    ("danske_03_quirks", "danske",
     ["contactless glyph run ))))", "DBchq cheque credit", "TPP boilerplate",
      "masked card token", "archive ref 0T012345-678901", "archive ref E012345 -678901",
      "archive ref UN01234 -567890"],
     fx_danske_quirks),
    ("danske_04_overlap_a", "danske",
     ["period-overlap de-dupe (statement A, shared tx on last row)"],
     fx_danske_overlap_a),
    ("danske_05_overlap_b", "danske",
     ["period-overlap de-dupe (statement B, shared tx on first row)"],
     fx_danske_overlap_b),
    ("danske_06_overdrawn", "danske",
     ["overdrawn (minus/debit) balance mid-statement", "recovers to credit"],
     fx_danske_overdrawn),
]


def main():
    os.makedirs(FIXTURES_DIR, exist_ok=True)
    os.makedirs(EXPECTED_DIR, exist_ok=True)
    for name, bank, quirks, fn in FIXTURES:
        build_fixture(name, bank, quirks, fn)

    manifest_path = os.path.join(FIXTURES_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(MANIFEST, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    print(f"\nWrote {len(MANIFEST)} fixtures + manifest.json")


if __name__ == "__main__":
    main()
