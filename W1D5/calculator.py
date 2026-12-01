def add(first_number: float, second_number: float) -> float:
    """Return the sum of two numbers."""
    return first_number + second_number


def subtract(first_number: float, second_number: float) -> float:
    """Return the difference of two numbers."""
    return first_number - second_number


def multiply(first_number: float, second_number: float) -> float:
    """Return the product of two numbers."""
    return first_number * second_number


def divide(first_number: float, second_number: float) -> float:
    """Return the quotient, raising ZeroDivisionError if the divisor is zero."""
    if second_number == 0:
        raise ZeroDivisionError("Cannot divide by zero.")
    return first_number / second_number


def calculate(first_number: float, operator: str, second_number: float) -> float:
    """Apply the requested arithmetic operator to two numbers."""
    if operator == "+":
        return add(first_number, second_number)
    if operator == "-":
        return subtract(first_number, second_number)
    if operator == "*":
        return multiply(first_number, second_number)
    if operator == "/":
        return divide(first_number, second_number)
    raise ValueError("Invalid operator. Choose +, -, *, or /.")


def main():
    """Read a calculation from the user and display its result."""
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