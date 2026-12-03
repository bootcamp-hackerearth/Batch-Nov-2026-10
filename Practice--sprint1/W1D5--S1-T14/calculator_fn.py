# Calculator using Functions

def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        return "Cannot divide by zero."
    return a / b


def calculator():
    first_number = float(input("Enter first number: "))
    operator = input("Choose operation (+, -, *, /): ")
    second_number = float(input("Enter second number: "))

    if operator == "+":
        result = add(first_number, second_number)

    elif operator == "-":
        result = subtract(first_number, second_number)

    elif operator == "*":
        result = multiply(first_number, second_number)

    elif operator == "/":
        result = divide(first_number, second_number)

    else:
        result = "Invalid operator."

    print("Result:", result)

calculator()