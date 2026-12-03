# Comprehension demos

# List Comprehension
numbers = [1, 2, 3, 4, 5]
squares1 = [number * number for number in numbers]
print("Example of List Comprehension")
print(f"{squares1} \n")

# List Comprehension with Condition
numbers = [1, 2, 3, 4, 5, 6]
even_numbers = [number for number in numbers if number % 2 == 0]
print("Example of List Comprehension with Condition")
print(f"{even_numbers} \n")

# Set Comprehension
numbers = [1, 2, 2, 3, 3, 4]
unique_numbers = {number for number in numbers}
print("Example of Set Comprehension")
print(f"{unique_numbers} \n")

# Dictionary Comprehension
numbers = [1, 2, 3, 4]
squares2 = {number: number * number for number in numbers}
print("Example of Dictionary Comprehension")
print(f"{squares2} \n")

# Comprehension with Condition
numbers = [1, 2, 3, 4, 5, 6]
even_squares = [number * number for number in numbers if number % 2 == 0]
print("Example of Comprehension with Condition")
print(f"{even_squares} \n")

# Nested Comprehension
pairs = [(x, y) for x in [1, 2] for y in [3, 4]]
print("Example of Nested Comprehension")
print(f"{pairs} \n")