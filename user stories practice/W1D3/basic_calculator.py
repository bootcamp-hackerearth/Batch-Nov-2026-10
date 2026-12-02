def calculate(first_number: float, operator: str, second_number: float) -> float:
    if operator == "+":
        return first_number + second_number
    if operator == "-":
        return first_number - second_number
    if operator == "*":
        return first_number * second_number
    if operator == "/":
        if second_number == 0:
            raise ZeroDivisionError("Cannot divide by zero.")
        return first_number / second_number
    raise ValueError("Invalid operator. Choose +, -, *, or /.")


def main() -> None:
    try:
        first_number = float(input("Enter the first number: "))
        operator = input("Enter an operator (+, -, *, /): ")
        second_number = float(input("Enter the second number: "))
        result = calculate(first_number, operator, second_number)
    except ValueError as error:
        print(f"Invalid input: {error}")
        return
    except ZeroDivisionError as error:
        print(error)
        return

    print(f"Result: {result}")


if __name__ == "__main__":
    main()