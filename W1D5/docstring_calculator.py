def add(a: float, b: float) -> float:
    """Return the sum of two numbers."""
    return a + b


def subtract(a: float, b: float) -> float:
    """Return the difference between two numbers (a - b)."""
    return a - b


def multiply(a: float, b: float) -> float:
    """Return the product of two numbers."""
    return a * b


def divide(a: float, b: float) -> float:
    """Return the quotient of two numbers (a / b).

    Raises:
        ZeroDivisionError: If b is zero.
    """
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero.")
    return a / b


def calculate(a: float, operator: str, b: float) -> float:
    """Dispatch an arithmetic operation based on the given operator."""
    operations = {
        "+": add,
        "-": subtract,
        "*": multiply,
        "/": divide,
    }
    if operator not in operations:
        raise ValueError(f"Unsupported operator: {operator}")
    return operations[operator](a, b)


def run_calculator() -> None:
    """Run an interactive command-line calculator loop."""
    print("Simple Calculator (type 'q' to quit)")
    while True:
        first_input = input("First number: ").strip()
        if first_input.lower() == "q":
            break

        op = input("Operator (+, -, *, /): ").strip()
        second_input = input("Second number: ").strip()

        try:
            num1 = float(first_input)
            num2 = float(second_input)
            result = calculate(num1, op, num2)
            print(f"Result: {result}\n")
        except ValueError as err:
            print(f"Input error: {err}\n")
        except ZeroDivisionError as err:
            print(f"Math error: {err}\n")


if __name__ == "__main__":
    run_calculator()