"""Seed sample catalog for the public online demo."""

from app.database import get_db

CATEGORIES = [
    "ألبان ومشتقات",
    "مخبوزات",
    "مشروبات",
    "بقوليات وتموين",
    "منظفات",
    "سناكات",
]

# barcode, name, category_name, purchase, sell, stock, unit
PRODUCTS = [
    ("6281000000011", "حليب كامل الدسم 1 لتر", "ألبان ومشتقات", 1500, 1750, 80, "قطعة"),
    ("6281000000028", "لبن رايب 500 مل", "ألبان ومشتقات", 900, 1250, 60, "قطعة"),
    ("6281000000035", "جبنة بيضاء 400غ", "ألبان ومشتقات", 2200, 3000, 40, "قطعة"),
    ("6281000000042", "خبز عربي طازج", "مخبوزات", 400, 750, 120, "قطعة"),
    ("6281000000059", "صمون همبرغر ×6", "مخبوزات", 1000, 1500, 50, "علبة"),
    ("6281000000066", "ماء معدني 0.5 لتر", "مشروبات", 200, 500, 200, "قطعة"),
    ("6281000000073", "عصير برتقال 1 لتر", "مشروبات", 1200, 1750, 70, "قطعة"),
    ("6281000000080", "مشروب غازي 330 مل", "مشروبات", 400, 750, 150, "قطعة"),
    ("6281000000097", "أرز بسمتي 5 كغ", "بقوليات وتموين", 8000, 10000, 30, "كيس"),
    ("6281000000103", "زيت نباتي 1 لتر", "بقوليات وتموين", 3200, 4500, 45, "قطعة"),
    ("6281000000110", "سكر ناعم 1 كغ", "بقوليات وتموين", 1000, 1500, 90, "كيس"),
    ("6281000000127", "شاي أسود 200غ", "بقوليات وتموين", 1800, 2500, 55, "علبة"),
    ("6281000000134", "معجون طماطم 400غ", "بقوليات وتموين", 900, 1250, 65, "علبة"),
    ("6281000000141", "منظف أرضيات 1 لتر", "منظفات", 1500, 2250, 40, "قطعة"),
    ("6281000000158", "صابون غسيل ملابس", "منظفات", 2000, 3000, 35, "علبة"),
    ("6281000000165", "شيبس بطاطا 30غ", "سناكات", 250, 500, 100, "قطعة"),
    ("6281000000172", "بسكويت شاي", "سناكات", 500, 750, 80, "علبة"),
    ("6281000000189", "شوكولاتة لوح", "سناكات", 600, 1000, 70, "قطعة"),
]


def ensure_demo_data():
    """Insert demo categories/products if the catalog is empty."""
    with get_db() as conn:
        product_count = conn.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
        if product_count > 0:
            return False

        cat_ids = {}
        for name in CATEGORIES:
            row = conn.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()
            if row:
                cat_ids[name] = row["id"]
            else:
                cur = conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
                cat_ids[name] = cur.lastrowid

        for barcode, name, cat_name, buy, sell, stock, unit in PRODUCTS:
            conn.execute(
                """INSERT INTO products
                   (barcode, name, category_id, purchase_price, sell_price, stock, alert_level, unit)
                   VALUES (?, ?, ?, ?, ?, ?, 5, ?)""",
                (barcode, name, cat_ids.get(cat_name), buy, sell, stock, unit),
            )

        conn.execute(
            """INSERT INTO settings (key, value) VALUES ('store_name', ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            ("أسواق المصطفى — تجربة",),
        )
        return True
