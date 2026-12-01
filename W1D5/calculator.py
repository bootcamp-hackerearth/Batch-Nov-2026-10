def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero")
    return a / b

OPERATIONS = {"+": add, "-": subtract, "*": multiply, "/": divide}

def calculate(a, op, b):
    if op not in OPERATIONS:
        raise ValueError(f"Unknown operator: {op}")
    return OPERATIONS[op](a, b)

if __name__ == "__main__":
    try:
        a = float(input("First number: "))
        op = input("Operator (+, -, *, /): ")
        b = float(input("Second number: "))
        print("Result:", calculate(a, op, b))
    except (ValueError, ZeroDivisionError) as e:
        print("Error:", e)