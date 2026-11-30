items = [("Coffee", 3.5, 2), ("Sandwich", 6.25, 1), ("Cookie", 1.2, 10)]

print(f"{'Item':<12}{'Price':>10}{'Qty':>6}{'Total':>12}")
print("-" * 40)
grand_total = 0
for name, price, qty in items:
    total = price * qty
    grand_total += total
    print(f"{name:<12}{price:>10.2f}{qty:>6}{total:>12,.2f}")
print("-" * 40)
print(f"{'Grand total':<28}{grand_total:>12,.2f}")