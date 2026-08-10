"""Seed sample products for testing."""

from app.database import get_db, init_db

SAMPLES = [
    ("6281000000011", "حليب كامل 1L", 1500, 1750, 50),
    ("6281000000028", "خبز عربي", 500, 750, 100),
    ("6281000000035", "بيض tray", 4000, 5000, 30),
    ("6281000000042", "ماء 0.5L", 250, 500, 200),
    ("6281000000059", "أرز 5kg", 8000, 10000, 25),
    ("6281000000066", "زيت 1L", 3500, 4500, 40),
    ("6281000000073", "سكر 1kg", 1200, 1500, 60),
    ("6281000000080", "شاي 200g", 2000, 2500, 35),
]


def seed():
    init_db()
    with get_db() as conn:
        for barcode, name, buy, sell, stock in SAMPLES:
            exists = conn.execute("SELECT id FROM products WHERE barcode=?", (barcode,)).fetchone()
            if not exists:
                conn.execute(
                    """INSERT INTO products (barcode, name, purchase_price, sell_price, stock, alert_level)
                       VALUES (?, ?, ?, ?, ?, 5)""",
                    (barcode, name, buy, sell, stock),
                )
    print("تم إضافة منتجات تجريبية")


if __name__ == "__main__":
    seed()
