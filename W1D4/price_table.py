def main():
    try:
        item_count = int(input("How many items? "))
    except ValueError:
        print("Please enter a valid whole number.")
        return

    if item_count < 1:
        print("Enter at least one item.")
        return

    items = []
    for index in range(1, item_count + 1):
        name = input(f"Enter the name of item {index}: ")
        try:
            price = float(input(f"Enter the price of {name}: "))
        except ValueError:
            print("Please enter a valid price.")
            return

        if price < 0:
            print("Price cannot be negative.")
            return
        items.append((name, price))

    print(f"\n{'Item':<20}{'Price':>10}")
    print("-" * 30)
    for name, price in items:
        print(f"{name:<20}{price:>10.2f}")


if __name__ == "__main__":
    main()
