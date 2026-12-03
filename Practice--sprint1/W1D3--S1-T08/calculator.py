# Simple Calculator

first_number = float(input("Enter first number: "))
operator = input("Choose operation (+, -, *, /): ")
second_number = float(input("Enter second number: "))

if operator == "+":
    result = first_number + second_number
    print("Result:", result)

elif operator == "-":
    result = first_number - second_number
    print("Result:", result)

elif operator == "*":
    result = first_number * second_number
    print("Result:", result)

elif operator == "/":
    if second_number == 0:
        print("Error: Cannot divide by zero.")
    else:
        result = first_number / second_number
        print("Result:", result)

else:
    print("Invalid operator!")