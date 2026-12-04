"""
The shop owner should be able to:
- Add a new item.
- Search for an item.
- Update an item's details.
- Delete an item.
- View all available items.
"""

# Build an Inventory Manager using dictionaries
inventory = []

def add_item():
    """Add a new item to the inventory."""

    item_id = int(input("Enter item ID: "))

    # Check whether the ID already exists
    for item in inventory:
        if item["id"] == item_id:
            print("An item with this ID already exists.")
            return

    name = input("Enter item name: ")
    quantity = int(input("Enter quantity: "))
    price = float(input("Enter price: "))

    new_item = {
        "id": item_id,
        "name": name,
        "quantity": quantity,
        "price": price
    }

    inventory.append(new_item)

    print("Item added successfully!")


def search_item():
    """Search for an item using its ID."""

    item_id = int(input("Enter item ID to search: "))

    for item in inventory:
        if item["id"] == item_id:
            print("Item found:", item)
            return

    print("Item not found.")


def update_item():
    """Update the quantity and price of an existing item."""

    item_id = int(input("Enter item ID to update: "))

    for item in inventory:
        if item["id"] == item_id:

            print("Current item:", item)

            new_quantity = int(input("Enter new quantity: "))
            new_price = float(input("Enter new price: "))

            item["quantity"] = new_quantity
            item["price"] = new_price

            print("Item updated successfully!")
            return

    print("Item not found.")


def delete_item():
    """Delete an item from the inventory."""

    item_id = int(input("Enter item ID to delete: "))

    for item in inventory:
        if item["id"] == item_id:
            inventory.remove(item)
            print("Item deleted successfully!")
            return

    print("Item not found.")


def view_inventory():
    """Display all items in the inventory."""

    if not inventory:
        print("Inventory is empty.")
        return

    print("\nCurrent Inventory")

    for item in inventory:
        print(
            f"ID: {item['id']} | "
            f"Name: {item['name']} | "
            f"Quantity: {item['quantity']} | "
            f"Price: Rs. {item['price']:.2f}"
        )


def main():
    """Display the inventory menu and handle user choices."""

    while True:

        print("\n===== INVENTORY MANAGER =====")
        print("1. Add Item")
        print("2. Search Item")
        print("3. Update Item")
        print("4. Delete Item")
        print("5. View Inventory")
        print("6. Exit")

        choice = input("Enter your choice: ")

        if choice == "1":
            add_item()

        elif choice == "2":
            search_item()

        elif choice == "3":
            update_item()

        elif choice == "4":
            delete_item()

        elif choice == "5":
            view_inventory()

        elif choice == "6":
            print("Exiting Inventory Manager.")
            break

        else:
            print("Invalid choice. Please try again.")


main()