"""A set:
- Stores unique elements.
- Does not guarantee insertion order.
- Can be modified.
- Supports mathematical set operations.
"""


# Set Operations on Student IDs
python_students = {101, 102, 103, 104, 105}
java_students = {104, 105, 106, 107, 108}

print("Python students:", python_students)
print("Java students:", java_students)

# 1. Students in both courses
common_students = python_students.intersection(java_students)
print("Students in both courses:", common_students)

# 2. Students in either course
all_students = python_students.union(java_students)
print("All unique students:", all_students)

# 3. Students only in Python
python_only = python_students.difference(java_students)
print("Only Python:", python_only)

# 4. Students only in Java
java_only = java_students.difference(python_students)
print("Only Java:", java_only)

# 5. Students in one course but not both
different_students = python_students.symmetric_difference(java_students)
print("In only one course:", different_students)