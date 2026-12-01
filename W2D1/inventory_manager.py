inventory = {}

while True:
    print("\n1. Add  2. Search  3. Update  4. Delete  5. Show All  6. Exit")
    choice = input("Choose an option: ").strip()

    if choice == "1":
        name = input("Item name: ").strip().lower()
        qty = int(input("Quantity: "))
        price = float(input("Price: "))
        inventory[name] = {"qty": qty, "price": price}
        print("Added!")

    elif choice == "2":
        name = input("Search item name: ").strip().lower()
        if name in inventory:
            item = inventory[name]
            print(f"{name.title()} -> Qty: {item['qty']}, Price: {item['price']}")
        else:
            print("Item not found.")

    elif choice == "3":
        name = input("Item name to update: ").strip().lower()
        if name in inventory:
            inventory[name]["qty"] = int(input("New quantity: "))
            inventory[name]["price"] = float(input("New price: "))
            print("Updated!")
        else:
            print("Item not found.")

    elif choice == "4":
        name = input("Item name to delete: ").strip().lower()
        if name in inventory:
            del inventory[name]
            print("Deleted!")
        else:
            print("Item not found.")

    elif choice == "5":
        if not inventory:
            print("Inventory is empty.")
        else:
            for name, item in inventory.items():
                print(f"{name.title()}: {item['qty']} pcs @ {item['price']} each")

    elif choice == "6":
        print("Goodbye!")
        break

    else:
        print("Invalid choice. Try 1-6.")