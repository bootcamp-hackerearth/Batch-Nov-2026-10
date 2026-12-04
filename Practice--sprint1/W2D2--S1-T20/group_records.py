"""
A normal dictionary gives an error when we try to access a key that doesn't exist.
defaultdict(list) automatically creates an empty list when a new key is accessed.
"""

from collections import defaultdict

employees = [
    {"name": "John", "department": "IT"},
    {"name": "David", "department": "HR"},
    {"name": "Mary", "department": "IT"},
    {"name": "Sara", "department": "HR"},
    {"name": "Alex", "department": "Finance"}
]

grouped_employees = defaultdict(list)

for employee in employees:
    department = employee["department"]
    name = employee["name"]

    grouped_employees[department].append(name)

for department, names in grouped_employees.items():
    print(department, ":", names)