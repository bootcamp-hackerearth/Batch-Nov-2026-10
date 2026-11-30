# 1. List comprehension: squares of even numbers from 1 to 10
even_squares = [x ** 2 for x in range(1, 11) if x % 2 == 0]

# 2. List comprehension: filter strings longer than 4 characters
words = ["hi", "python", "code", "loop", "comprehension"]
long_words = [w for w in words if len(w) > 4]

# 3. List comprehension with conditional expression (if/else)
labels = ["even" if n % 2 == 0 else "odd" for n in range(1, 6)]

# 4. Nested list comprehension: flatten a 2D matrix
matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
flattened = [num for row in matrix for num in row]

# 5. Nested list comprehension: coordinate pairs (i, j) where i != j
pairs = [(i, j) for i in range(3) for j in range(3) if i != j]

# 6. Set comprehension: unique lowercase first letters
names = ["Alice", "bob", "Charlie", "anna", "Brian"]
first_letters = {name[0].lower() for name in names}

# 7. Dictionary comprehension: map numbers to their cubes
cubes = {n: n ** 3 for n in range(1, 6)}

# 8. Dictionary comprehension: swap keys and values
original = {"a": 1, "b": 2, "c": 3}
swapped = {value: key for key, value in original.items()}

# 9. Dictionary comprehension with filter: keep scores >= 75
scores = {"Aarav": 88, "Meera": 72, "Rohan": 91, "Diya": 64}
honors = {student: score for student, score in scores.items() if score >= 75}

# 10. Generator expression (lazy comprehension): sum of squares from 1 to 100
sum_of_squares = sum(x ** 2 for x in range(1, 101))

print("1. Even squares:", even_squares)
print("2. Long words:", long_words)
print("3. Labels:", labels)
print("4. Flattened:", flattened)
print("5. Pairs:", pairs)
print("6. First letters:", first_letters)
print("7. Cubes:", cubes)
print("8. Swapped:", swapped)
print("9. Honors:", honors)
print("10. Sum of squares:", sum_of_squares)