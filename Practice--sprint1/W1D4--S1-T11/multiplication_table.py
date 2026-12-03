# Multiplication Tables from 1 to 5

for number in range(1, 6):

    print("\nMultiplication Table:", number)

    for multiplier in range(1, 11):

        result = number * multiplier

        print(number, "x", multiplier, "=", result)