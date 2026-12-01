python_students = ["S101", "S102", "S103", "S104", "S102"]
git_students = ["S103", "S104", "S105", "S106"]

python_set = set(python_students)
git_set = set(git_students)

print("Unique Python students:", python_set)
print("Unique Git students:   ", git_set)

# All unique students across both courses (union)
all_students = python_set | git_set
print("In either course (union):          ", sorted(all_students))

# Students enrolled in both courses (intersection)
both_courses = python_set & git_set
print("In both courses (intersection):    ", sorted(both_courses))

# Python students not in Git (difference)
only_python = python_set - git_set
print("Only in Python (difference):       ", sorted(only_python))

# Students in one course, but not both (symmetric difference)
one_course_only = python_set ^ git_set
print("In only one course (sym. diff.):   ", sorted(one_course_only))

# Membership & subset checks
print("Is S101 in Python?", "S101" in python_set)
print("Are both_courses a subset of python_set?", both_courses.issubset(python_set))