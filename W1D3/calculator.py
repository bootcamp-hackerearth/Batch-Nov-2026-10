
def calculate(a, op, b):
    if op == "+":
        return a + b
    elif op == "-":
        return a - b
    elif op == "*":
        return a * b
    elif op == "/":
        if b == 0:
            return "Error: division by zero"
        return a / b
    else:
        return "Error: unknown operator"

a = float(input("enter first number: "))
op = input("Operator (+, -, *, /): ")
b = float(input("enter second number: "))
print("Result:", calculate(a, op, b))