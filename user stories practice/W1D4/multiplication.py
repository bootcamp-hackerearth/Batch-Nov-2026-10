def main():
    try:
        number = int(input("Enter a number: "))
    except ValueError:
        print("Please enter a valid whole number.")
        return

    for multiplier in range(1, 11):
        print(f"{number} x {multiplier} = {number * multiplier}")


if __name__ == "__main__":
    main()