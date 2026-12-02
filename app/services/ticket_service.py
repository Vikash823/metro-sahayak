
import qrcode
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from app.db import get_connection


# ----------------------------------
# LOAD PROFESSIONAL FONTS
# ----------------------------------

def load_font(size, bold=False):

    font_name = "arialbd.ttf" if bold else "arial.ttf"

    font_paths = [
        Path("C:/Windows/Fonts") / font_name,
        Path(
            "/usr/share/fonts/truetype/dejavu"
        ) / (
            "DejaVuSans-Bold.ttf"
            if bold else "DejaVuSans.ttf"
        )
    ]

    for path in font_paths:

        if path.exists():
            return ImageFont.truetype(str(path), size)

    return ImageFont.load_default(size=size)


# ----------------------------------
# RETRIEVE TICKET DETAILS
# ----------------------------------

def get_ticket(ticket_id):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT
                t.*,
                b.booking_status,
                b.is_simulated,
                b.fare_per_person_paise,
                b.passengers,
                s.station_name AS source,
                d.station_name AS destination
            FROM tickets t
            JOIN bookings b
                ON t.booking_id = b.booking_id
            JOIN stations s
                ON b.source_station_id = s.station_id
            JOIN stations d
                ON b.destination_station_id = d.station_id
            WHERE t.ticket_id = ?
        """, (ticket_id,)).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


# ----------------------------------
# GENERATE PROFESSIONAL QR TICKET
# ----------------------------------

def generate_ticket_qr(ticket_id):

    ticket = get_ticket(ticket_id)

    if ticket is None:
        raise ValueError("Ticket not found")

    if ticket["booking_status"] != "CONFIRMED":
        raise ValueError("Booking is not confirmed")

    if not ticket["is_simulated"]:
        raise ValueError("Only simulated tickets supported")

    if ticket["ticket_status"] != "TEST_ISSUED":
        raise ValueError("Ticket is not active")

    # Theme colours

    GREEN = "#145C43"
    DARK = "#172B22"
    GREY = "#64748B"
    LIGHT = "#E5EAE7"
    RED = "#B91C1C"
    WHITE = "#FFFFFF"

    WIDTH = 800
    HEIGHT = 1120

    # Fonts

    title_font = load_font(42, bold=True)
    station_font = load_font(38, bold=True)
    heading_font = load_font(24, bold=True)
    body_font = load_font(25)
    small_font = load_font(19)
    value_font = load_font(34, bold=True)

    image = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        WHITE
    )

    draw = ImageDraw.Draw(image)

    # Header

    draw.rectangle(
        (0, 0, WIDTH, 155),
        fill=GREEN
    )

    draw.text(
        (35, 25),
        "Metro Sahayak",
        font=title_font,
        fill=WHITE
    )

    draw.text(
        (35, 85),
        "Mumbai Metro | Single Journey",
        font=body_font,
        fill="#CDE8D8"
    )

    draw.text(
        (35, 120),
        "DEMONSTRATION TICKET",
        font=small_font,
        fill=WHITE
    )

    # Source station

    draw.text(
        (35, 185),
        "BOARDING STATION",
        font=heading_font,
        fill=GREY
    )

    draw.text(
        (35, 220),
        ticket["source"],
        font=station_font,
        fill=DARK
    )

    draw.line(
        (35, 280, 765, 280),
        fill=LIGHT,
        width=3
    )

    # Destination station

    draw.text(
        (35, 305),
        "DESTINATION STATION",
        font=heading_font,
        fill=GREY
    )

    draw.text(
        (35, 340),
        ticket["destination"],
        font=station_font,
        fill=DARK
    )

    draw.line(
        (35, 410, 765, 410),
        fill=LIGHT,
        width=3
    )

    # Passenger and fare

    draw.text(
        (35, 435),
        "PASSENGER",
        font=heading_font,
        fill=GREY
    )

    draw.text(
        (35, 475),
        f"{ticket['passenger_number']:02d}",
        font=value_font,
        fill=DARK
    )

    fare = ticket["fare_per_person_paise"] / 100

    draw.text(
        (440, 435),
        "TEST FARE",
        font=heading_font,
        fill=GREY
    )

    draw.text(
        (440, 475),
        f"Rs. {fare:.2f}",
        font=value_font,
        fill=GREEN
    )

    draw.line(
        (35, 535, 765, 535),
        fill=LIGHT,
        width=3
    )

    # Generate QR code

    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=4
    )

    qr.add_data(ticket["qr_payload"])
    qr.make(fit=True)

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    ).convert("RGB")

    # Preserve equal-sized QR modules

    scale = max(1, 380 // qr_image.width)

    qr_image = qr_image.resize(
        (
            qr_image.width * scale,
            qr_image.height * scale
        ),
        Image.Resampling.NEAREST
    )

    qr_x = (WIDTH - qr_image.width) // 2
    qr_y = 555 + (380 - qr_image.height) // 2

    image.paste(
        qr_image,
        (qr_x, qr_y)
    )

    # Ticket reference

    draw.text(
        (WIDTH // 2, 945),
        "TICKET REFERENCE",
        font=heading_font,
        fill=GREY,
        anchor="mt"
    )

    draw.text(
        (WIDTH // 2, 980),
        ticket_id,
        font=small_font,
        fill=DARK,
        anchor="mt"
    )

    # Simulation disclaimer

    draw.rectangle(
        (0, 1030, WIDTH, HEIGHT),
        fill=RED
    )

    draw.text(
        (WIDTH // 2, 1060),
        "SIMULATED - NOT VALID FOR TRAVEL",
        font=heading_font,
        fill=WHITE,
        anchor="mt"
    )

    # Return PNG image

    buffer = BytesIO()

    image.save(buffer, format="PNG")
    buffer.seek(0)

    return buffer
