
def display_menu():
    print("\n====================================")
    print(" CUSTOMER SEGMENTATION & PROFILING")
    print("====================================")
    print("1. Process Customer Data")
    print("2. Run Customer Matching")
    print("3. Generate Golden Profiles")
    print("4. Manage Customer Consent")
    print("5. Build Customer Segments")
    print("6. Refresh & Export Segments")
    print("0. Exit")


def main():
    while True:
        display_menu()

        choice = input("\nEnter your choice: ")

        if choice == "1":
            print("Customer data processing selected.")

        elif choice == "2":
            print("Customer matching selected.")

        elif choice == "3":
            print("Golden Profile generation selected.")

        elif choice == "4":
            print("Consent management selected.")

        elif choice == "5":
            print("Customer segmentation selected.")

        elif choice == "6":
            print("Segment refresh and export selected.")

        elif choice == "0":
            print("Thank you for using the application!")
            break

        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()