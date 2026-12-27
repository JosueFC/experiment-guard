"""A small made-up CSV in the layout of the real Upworthy file."""

import csv

CSV_NAME = "upworthy-archive-exploratory-packages-03.12.2020.csv"

# Same columns and order as the real file, whose first column has no name.
HEADER = [
    "",
    "created_at",
    "updated_at",
    "clickability_test_id",
    "excerpt",
    "headline",
    "lede",
    "slug",
    "eyecatcher_id",
    "impressions",
    "clicks",
    "significance",
    "first_place",
    "winner",
    "share_text",
    "square",
    "test_week",
]

# package_id, test_id, created_at, impressions, clicks
ARMS = [
    # Tests "9" and "10" tie on their earliest arm. The latest arm of "9" comes
    # first, so using the latest arm would reverse their order.
    (0, "9", "2013-03-01 09:00:00.125", 1000, 21),
    (1, "9", "2013-03-01 09:01:00.000", 1050, 23),
    # The earliest arm of "10" is not its first package.
    (2, "10", "2013-03-01 09:02:00.000", 980, 19),
    (3, "10", "2013-03-01 09:00:00.125", 1020, 24),
    (4, "10", "2013-03-01 09:04:00.000", 1040, 26),
    # Arms on both sides of the window start, the later one exactly on it.
    (5, "straddle", "2013-06-24 23:59:59.500", 1200, 30),
    (6, "straddle", "2013-06-25 00:00:00.000", 1100, 25),
    # Every arm on the window's last day.
    (7, "last-inside", "2014-01-10 12:00:00.250", 1500, 45),
    (8, "last-inside", "2014-01-10 23:59:59.999", 1400, 38),
    # Starts exactly when the window has ended.
    (9, "first-after", "2014-01-11 00:00:00.000", 900, 20),
    (10, "first-after", "2014-01-11 00:05:00.000", 950, 22),
    # Every arm on the day before the window starts.
    (11, "last-before", "2013-06-24 10:00:00.750", 1300, 33),
    (12, "last-before", "2013-06-24 18:30:00.000", 1250, 31),
]


def write_csv(path):
    """Write ARMS in the real file's layout, in reverse order."""
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        for package_id, test_id, created_at, impressions, clicks in reversed(ARMS):
            values = {
                "": package_id,
                "created_at": created_at,
                "updated_at": "2016-04-02 16:25:54.021",
                "clickability_test_id": test_id,
                "excerpt": "Made-up excerpt",
                "headline": 'A made-up, "quoted" headline',
                "lede": "<p>Made-up lede, with a comma.</p>",
                "slug": f"made-up-{package_id}",
                "eyecatcher_id": "image-1",
                "impressions": impressions,
                "clicks": clicks,
                "significance": 1.8,
                "first_place": package_id % 2 == 0,
                "winner": False,
                "share_text": "",
                "square": "",
                "test_week": 201310,
            }
            writer.writerow([values[name] for name in HEADER])
