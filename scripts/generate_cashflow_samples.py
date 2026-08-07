#!/usr/bin/env python3
"""Generate sample cash-flow documents for FlowVector upload testing."""

from pathlib import Path

from fpdf import FPDF

OUT_DIR = Path(__file__).resolve().parents[1] / "sample-data" / "cashflow-test"


class SamplePDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)

    def section(self, title: str) -> None:
        self.set_font("Helvetica", "B", 12)
        self.cell(0, 8, title, ln=True)
        self.ln(2)

    def body_line(self, text: str) -> None:
        self.set_font("Helvetica", "", 11)
        self.cell(0, 6, text, ln=True)


def write_pdf(filename: str, builder) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf = SamplePDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    builder(pdf)
    path = OUT_DIR / filename
    pdf.output(str(path))
    return path


def vendor_invoice_acme(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "INVOICE", ln=True)
    pdf.ln(4)
    pdf.section("Acme Cloud Services Inc.")
    pdf.body_line("500 Market Street, San Francisco, CA 94105")
    pdf.body_line("payments@acmecloud.com")
    pdf.ln(4)
    pdf.body_line("Invoice Number: INV-2024-1847")
    pdf.body_line("Invoice Date: 2024-01-15")
    pdf.body_line("Due Date: 2024-02-14")
    pdf.ln(4)
    pdf.section("Bill To:")
    pdf.body_line("FlowVector Labs LLC")
    pdf.body_line("1200 Congress Ave, Austin, TX 78701")
    pdf.ln(4)
    pdf.section("Line Items")
    pdf.body_line("Description                          Qty    Amount")
    pdf.body_line("Cloud hosting - January 2024           1    $299.00")
    pdf.body_line("API overage charges                      1    $127.50")
    pdf.body_line("Premium support plan                     1     $99.00")
    pdf.ln(4)
    pdf.body_line("Subtotal:                                    $525.50")
    pdf.body_line("Tax (8.25%):                                  $43.35")
    pdf.body_line("Total Due:                                   $568.85")
    pdf.ln(4)
    pdf.body_line("Payment Terms: Net 30")


def customer_invoice_flowvector(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "INVOICE", ln=True)
    pdf.ln(4)
    pdf.section("FlowVector Labs LLC")
    pdf.body_line("1200 Congress Ave, Austin, TX 78701")
    pdf.body_line("billing@flowvector.io")
    pdf.ln(4)
    pdf.body_line("Invoice Number: FV-2024-0092")
    pdf.body_line("Invoice Date: 2024-02-01")
    pdf.body_line("Due Date: 2024-03-03")
    pdf.ln(4)
    pdf.section("Bill To:")
    pdf.body_line("Bright Retail Co.")
    pdf.body_line("88 Commerce Blvd, Denver, CO 80202")
    pdf.ln(4)
    pdf.section("Line Items")
    pdf.body_line("Cash-flow analysis platform - Q1 2024      1   $2,400.00")
    pdf.body_line("Onboarding & setup                         1     $500.00")
    pdf.ln(4)
    pdf.body_line("Subtotal:                                  $2,900.00")
    pdf.body_line("Tax (0%):                                      $0.00")
    pdf.body_line("Total Due:                                 $2,900.00")
    pdf.ln(4)
    pdf.body_line("Thank you for your business.")


def receipt_office_supplies(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "RECEIPT", ln=True)
    pdf.ln(4)
    pdf.section("Staples Store #4421")
    pdf.body_line("2100 Lamar Blvd, Austin, TX 78705")
    pdf.body_line("Receipt Date: 2024-01-22")
    pdf.body_line("Transaction ID: TXN-8847291")
    pdf.ln(4)
    pdf.body_line("Copy paper (5 reams)                    $24.99")
    pdf.body_line("Printer toner cartridge                 $89.99")
    pdf.body_line("Sticky notes & pens                     $12.47")
    pdf.ln(4)
    pdf.body_line("Subtotal:                              $127.45")
    pdf.body_line("Tax:                                     $10.50")
    pdf.body_line("Total:                                  $137.95")
    pdf.ln(4)
    pdf.body_line("Payment Method: Visa ending 4242")
    pdf.body_line("Thank you for your purchase!")


def receipt_saas_subscription(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "RECEIPT", ln=True)
    pdf.ln(4)
    pdf.section("Notion Labs Inc.")
    pdf.body_line("Receipt Date: 2024-02-05")
    pdf.ln(4)
    pdf.body_line("Notion Team Plan - Monthly                $48.00")
    pdf.ln(4)
    pdf.body_line("Subtotal:                                 $48.00")
    pdf.body_line("Tax:                                       $3.96")
    pdf.body_line("Total:                                    $51.96")
    pdf.ln(4)
    pdf.body_line("Payment Method: Mastercard ending 8210")
    pdf.body_line("Paid - Thank you for your purchase")


def bank_statement_jan2024(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "ACCOUNT STATEMENT", ln=True)
    pdf.ln(4)
    pdf.section("First National Bank")
    pdf.body_line("Account Name: FlowVector Labs - Business Checking")
    pdf.body_line("Account Number: ****4829")
    pdf.body_line("Statement Period: 2024-01-01 to 2024-01-31")
    pdf.ln(4)
    pdf.body_line("Opening Balance:                          $12,450.00")
    pdf.ln(4)
    pdf.section("Transactions")
    pdf.set_font("Courier", "", 9)
    lines = [
        "Date        Description                      Amount      Balance",
        "2024-01-03  Client payment - Bright Retail   +2,900.00   15,350.00",
        "2024-01-05  AWS cloud services                 -312.40   15,037.60",
        "2024-01-08  Payroll - January                  -4,200.00   10,837.60",
        "2024-01-10  Stripe payout                      +1,240.00   12,077.60",
        "2024-01-12  Office rent                        -1,800.00   10,277.60",
        "2024-01-15  Acme Cloud INV-1847                  -568.85    9,708.75",
        "2024-01-18  Google Workspace                     -72.00    9,636.75",
        "2024-01-22  Staples office supplies             -137.95    9,498.80",
        "2024-01-25  Client payment - Nova SaaS         +1,500.00   10,998.80",
        "2024-01-28  Insurance premium                    -425.00   10,573.80",
        "2024-01-31  Bank service fee                      -15.00   10,558.80",
    ]
    for line in lines:
        pdf.cell(0, 5, line, ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.body_line("Closing Balance:                          $10,558.80")


def vendor_invoice_payroll_services(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "INVOICE", ln=True)
    pdf.ln(4)
    pdf.section("Gusto Payroll Services")
    pdf.body_line("525 20th Street, San Francisco, CA 94107")
    pdf.ln(4)
    pdf.body_line("Invoice Number: GUS-2024-5521")
    pdf.body_line("Invoice Date: 2024-02-08")
    pdf.body_line("Due Date: 2024-02-15")
    pdf.ln(4)
    pdf.section("Bill To:")
    pdf.body_line("FlowVector Labs LLC")
    pdf.ln(4)
    pdf.body_line("Payroll processing - February 2024         $189.00")
    pdf.body_line("Benefits administration                    $156.00")
    pdf.ln(4)
    pdf.body_line("Subtotal:                                  $345.00")
    pdf.body_line("Tax:                                         $0.00")
    pdf.body_line("Total Due:                                 $345.00")


def main() -> None:
    docs = [
        ("01_vendor_invoice_acme_cloud.pdf", vendor_invoice_acme, "invoice", "payable"),
        ("02_customer_invoice_flowvector.pdf", customer_invoice_flowvector, "invoice", "receivable"),
        ("03_receipt_office_supplies.pdf", receipt_office_supplies, "receipt", None),
        ("04_receipt_saas_notion.pdf", receipt_saas_subscription, "receipt", None),
        ("05_bank_statement_jan_2024.pdf", bank_statement_jan2024, "bank_statement", None),
        ("06_vendor_invoice_gusto_payroll.pdf", vendor_invoice_payroll_services, "invoice", "payable"),
    ]
    print(f"Generating {len(docs)} sample documents in {OUT_DIR}\n")
    for filename, builder, doc_type, flow in docs:
        path = write_pdf(filename, builder)
        flow_note = f", flow_direction={flow}" if flow else ""
        print(f"  {path.name}  ({doc_type}{flow_note})")
    print("\nDone.")


if __name__ == "__main__":
    main()
