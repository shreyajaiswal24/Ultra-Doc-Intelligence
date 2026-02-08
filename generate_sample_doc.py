"""Generate a realistic TMS logistics PDF document (Bill of Lading)."""

from fpdf import FPDF


class TMSDocument(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 18)
        self.cell(0, 10, "TRANSLOGIX TMS", ln=True, align="C")
        self.set_font("Helvetica", "", 10)
        self.cell(0, 6, "Transportation Management System", ln=True, align="C")
        self.cell(0, 6, "1200 Logistics Parkway, Suite 400, Dallas, TX 75201", ln=True, align="C")
        self.cell(0, 6, "Phone: (214) 555-0198 | Fax: (214) 555-0199", ln=True, align="C")
        self.line(10, self.get_y() + 3, 200, self.get_y() + 3)
        self.ln(8)

    def footer(self):
        self.set_y(-20)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 5, "TransLogix TMS - Confidential Shipping Document", align="C", ln=True)
        self.cell(0, 5, f"Page {self.page_no()}/{{nb}}", align="C")

    def section_title(self, title):
        self.set_fill_color(41, 65, 122)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 11)
        self.cell(0, 8, "  " + title, ln=True, fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(2)

    def field_row(self, label, value, width_label=55, width_value=130):
        self.set_font("Helvetica", "B", 9)
        self.cell(width_label, 6, label + ":", align="R")
        self.set_font("Helvetica", "", 9)
        self.cell(width_value, 6, "  " + str(value), ln=True)


def generate_bol():
    pdf = TMSDocument()
    pdf.alias_nb_pages()
    pdf.add_page()

    # Document Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 12, "BILL OF LADING / FREIGHT SHIPMENT ORDER", ln=True, align="C")
    pdf.ln(3)

    # Shipment Reference
    pdf.section_title("SHIPMENT INFORMATION")
    pdf.field_row("Shipment ID / BOL Number", "BOL-2025-007891")
    pdf.field_row("PRO Number", "PRO-4456789")
    pdf.field_row("Purchase Order", "PO-2025-03412")
    pdf.field_row("Date Issued", "January 28, 2025")
    pdf.field_row("Transportation Mode", "FTL (Full Truckload)")
    pdf.field_row("Equipment Type", "53' Dry Van")
    pdf.field_row("Service Level", "Standard Ground - 3 to 5 Business Days")
    pdf.ln(4)

    # Shipper Info
    pdf.section_title("SHIPPER (ORIGIN)")
    pdf.field_row("Company Name", "Pacific Coast Manufacturing Inc.")
    pdf.field_row("Contact Person", "James L. Richardson")
    pdf.field_row("Phone", "(562) 555-0147")
    pdf.field_row("Email", "j.richardson@paccoastmfg.com")
    pdf.field_row("Address", "8400 Industrial Boulevard, Unit 12")
    pdf.field_row("City / State / ZIP", "Long Beach, CA 90810")
    pdf.field_row("Pickup Date", "February 3, 2025")
    pdf.field_row("Pickup Time Window", "08:00 AM - 12:00 PM PST")
    pdf.field_row("Loading Dock", "Dock 7B - Rear Entrance")
    pdf.ln(4)

    # Consignee Info
    pdf.section_title("CONSIGNEE (DESTINATION)")
    pdf.field_row("Company Name", "Midwest Distribution Center LLC")
    pdf.field_row("Contact Person", "Sarah K. Thompson")
    pdf.field_row("Phone", "(312) 555-0283")
    pdf.field_row("Email", "s.thompson@midwestdc.com")
    pdf.field_row("Address", "2100 Commerce Drive, Building A")
    pdf.field_row("City / State / ZIP", "Chicago, IL 60632")
    pdf.field_row("Delivery Date", "February 6, 2025")
    pdf.field_row("Delivery Time Window", "06:00 AM - 10:00 AM CST")
    pdf.field_row("Receiving Dock", "Dock 3 - North Side")
    pdf.ln(4)

    # Carrier Info
    pdf.section_title("CARRIER INFORMATION")
    pdf.field_row("Carrier Name", "Eagle Express Freight Lines")
    pdf.field_row("MC Number", "MC-784512")
    pdf.field_row("DOT Number", "DOT-2891034")
    pdf.field_row("Driver Name", "Michael R. Santos")
    pdf.field_row("Driver Phone", "(817) 555-0392")
    pdf.field_row("Truck Number", "TRK-2247")
    pdf.field_row("Trailer Number", "TRL-8891")
    pdf.field_row("Insurance Policy", "INS-FRT-2025-44210")
    pdf.ln(4)

    # NEW PAGE for cargo and financial details
    pdf.add_page()

    # Cargo Details
    pdf.section_title("CARGO DETAILS")
    pdf.ln(2)

    # Table header
    pdf.set_fill_color(220, 220, 220)
    pdf.set_font("Helvetica", "B", 8)
    headers = [("Item", 8), ("Description", 52), ("Qty", 12), ("Weight (lbs)", 22),
               ("Dimensions", 28), ("Class", 14), ("NMFC", 18), ("Hazmat", 14)]
    for h, w in headers:
        pdf.cell(w, 7, h, border=1, align="C", fill=True)
    pdf.ln()

    # Table rows
    pdf.set_font("Helvetica", "", 8)
    cargo_items = [
        ("1", "Industrial Automotive Parts - Engine Components", "24", "12,500",
         "48x40x48 in", "85", "87320-02", "No"),
        ("2", "Steel Brake Assemblies - Heavy Duty", "36", "8,200",
         "48x40x36 in", "85", "87320-05", "No"),
        ("3", "Electronic Control Modules (ECM)", "12", "1,800",
         "24x24x18 in", "70", "14620-01", "No"),
        ("4", "Hydraulic Pump Units - Sealed Crates", "8", "4,500",
         "36x36x30 in", "92.5", "34700-03", "No"),
    ]

    for item in cargo_items:
        widths = [8, 52, 12, 22, 28, 14, 18, 14]
        for val, w in zip(item, widths):
            pdf.cell(w, 6, val, border=1, align="C")
        pdf.ln()

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(55, 7, "Total Pieces:", align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(40, 7, "  80 units on 6 pallets", ln=True)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(55, 7, "Total Gross Weight:", align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(40, 7, "  27,000 lbs (12,247 kg)", ln=True)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(55, 7, "Commodity:", align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(80, 7, "  Automotive Parts and Industrial Equipment", ln=True)
    pdf.ln(4)

    # Financial
    pdf.section_title("RATE AND CHARGES")
    pdf.field_row("Base Freight Rate", "$3,850.00 USD")
    pdf.field_row("Fuel Surcharge (18%)", "$693.00 USD")
    pdf.field_row("Accessorial - Liftgate", "$150.00 USD")
    pdf.field_row("Accessorial - Inside Delivery", "$0.00 (Not Required)")
    pdf.field_row("Detention Charges", "$0.00 (2 hrs free time included)")
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(55, 8, "TOTAL RATE:", align="R")
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(80, 8, "  $4,693.00 USD", ln=True)
    pdf.field_row("Currency", "USD (United States Dollar)")
    pdf.field_row("Payment Terms", "Net 30 days from delivery date")
    pdf.field_row("Billing Reference", "INV-2025-ECF-007891")
    pdf.ln(4)

    # Special Instructions
    pdf.section_title("SPECIAL INSTRUCTIONS AND HANDLING REQUIREMENTS")
    pdf.set_font("Helvetica", "", 9)
    instructions = [
        "1. TEMPERATURE SENSITIVE: Electronic Control Modules (Item 3) must not be exposed to temperatures below 32F or above 120F during transit.",
        "2. FRAGILE HANDLING: Hydraulic Pump Units (Item 4) are sealed in custom crates. Do NOT stack other cargo on top. Keep upright at all times.",
        "3. DRIVER REQUIREMENTS: Driver must have valid TWIC card for origin facility access. Check in at security gate upon arrival.",
        "4. LOADING INSTRUCTIONS: Load Items 3 and 4 last (nearest to doors) for first-off delivery. Use load bars to secure all pallets.",
        "5. PROOF OF DELIVERY: Obtain signature from authorized receiving personnel only. Photograph all shipment seals before and after opening.",
        "6. APPOINTMENT REQUIRED: Both pickup and delivery are by appointment only. Call 2 hours ahead of arrival at both locations.",
        "7. SEAL NUMBERS: Apply carrier seal at origin. Record seal number: Expected seal TL-90042. Do NOT break seal except at final destination.",
    ]
    for inst in instructions:
        pdf.multi_cell(0, 5, inst)
        pdf.ln(1)
    pdf.ln(3)

    # Signatures
    pdf.section_title("AUTHORIZATION AND SIGNATURES")
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 9)

    pdf.cell(60, 5, "________________________________", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "________________________________", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "________________________________", align="C", ln=True)

    pdf.cell(60, 5, "Shipper Signature", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "Carrier / Driver Signature", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "Consignee Signature", align="C", ln=True)

    pdf.ln(3)
    pdf.cell(60, 5, "Date: ________________", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "Date: ________________", align="C")
    pdf.cell(10, 5, "")
    pdf.cell(60, 5, "Date: ________________", align="C", ln=True)

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 4,
        "DISCLAIMER: This Bill of Lading is issued subject to the terms and conditions of the Carrier's tariff and applicable federal regulations (49 CFR). "
        "The shipper certifies that the commodities described herein are properly classified, packaged, marked, and labeled in compliance with DOT and FMCSA regulations. "
        "Carrier liability is limited per the Carmack Amendment unless additional cargo insurance is purchased. "
        "Any claims must be filed within 9 months of delivery date per 49 CFR 370.3."
    )

    # Save
    output_path = "sample_documents/TMS_Bill_of_Lading_BOL-2025-007891.pdf"
    pdf.output(output_path)
    print(f"PDF saved to: {output_path}")


if __name__ == "__main__":
    generate_bol()
