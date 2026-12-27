from app.packs import Document, Pack

HOURS = {d: ("10:00", "20:00") for d in ("mon", "tue", "wed", "thu", "fri", "sat")} | {"sun": None}


def make_pack(**changes) -> Pack:
    values = dict(
        id="test-clinic",
        name="Test Clinic",
        tagline="A clinic for tests",
        kind="dental clinic",
        about="A dental clinic.",
        colours=dict(primary="#123456", accent="#abcdef", background="#ffffff"),
        greeting="Hello",
        actions=["search_catalog", "find_department", "book_appointment", "enquiry"],
        safety="clinic",
        hours=HOURS,
        documents=[
            Document(
                title="Timings",
                filename="timings.md",
                text="# Timings\n\n## Opening hours\nOpen Monday to Saturday, 10 am to 8 pm. Closed on Sundays.\n\n"
                "## Parking\nFree parking for 6 cars behind the building.",
            )
        ],
        data={
            "catalog": [
                {"id": "rct", "name": "Root canal treatment", "price": 4000, "price_to": 7000, "unit": "per tooth",
                 "category": "Treatment", "note": "The crown is not included.", "aliases": ["rct", "root canal"]},
                {"id": "cleaning", "name": "Teeth cleaning", "price": 1200, "category": "Treatment",
                 "aliases": ["scaling"]},
            ],
            "staff": [
                {"id": "asha", "name": "Dr. Asha Test", "department": "General dentistry",
                 "treats": ["root canal", "cleaning", "tooth pain"], "days": ["mon", "tue", "wed", "thu", "fri", "sat"],
                 "from": "10:00", "to": "13:00"}
            ],
        },
    )
    return Pack(**{**values, **changes})
