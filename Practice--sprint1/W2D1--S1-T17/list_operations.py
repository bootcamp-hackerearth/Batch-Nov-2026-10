"""A list:
- Maintains insertion order.
- Allows duplicate values.
- Can be modified after creation.
- Can store different data types.
"""


# List Operations
fruits = ["Apple", "Banana", "Orange"]

# Display the complete list
print("Original list:", fruits)

# Access an element
print("First fruit:", fruits[0])

# Add an element
fruits.append("Mango")
print("After append:", fruits)

# Insert an element at a specific position
fruits.insert(1, "Grapes")
print("After insert:", fruits)

# Remove an element by value
fruits.remove("Banana")
print("After remove:", fruits)

# Remove an element using its index
removed_fruit = fruits.pop(0)
print("Removed fruit:", removed_fruit)
print("After pop:", fruits)

# Find the number of elements
print("Total fruits:", len(fruits))

# Check whether an element exists
print("Is Mango available?", "Mango" in fruits)

# Sort the list
fruits.sort()
print("Sorted list:", fruits)

# Loop through the list
for fruit in fruits:
    print(fruit)


# Reference
original = [10, 20, 30]
second = original
second.append(40)

print("Original:", original) # Original: [10, 20, 30, 40]
print("Second:", second) # Second: [10, 20, 30, 40]
"""
Because second = original does not create a new list
Both variables refer to the same list object in memory
"""

# copy
original = [10, 20, 30]
second = original.copy()
second.append(40)

print("Original:", original) # Original: [10, 20, 30]
print("Second:", second) # Second: [10, 20, 30, 40]