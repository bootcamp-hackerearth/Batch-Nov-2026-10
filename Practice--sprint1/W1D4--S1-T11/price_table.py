# Product Price Table

products = [
    ("Notebook", 60),
    ("Pen", 10),
    ("Pencil", 5),
    ("School Bag", 800),
    ("Water Bottle", 220)
]

print("-" * 45)

print(f"{'Product':<20}{'Price (Rs.)':>15}")

print("-" * 45)

for product, price in products:

    print(f"{product:<20}{price:>15.2f}")

print("-" * 45)