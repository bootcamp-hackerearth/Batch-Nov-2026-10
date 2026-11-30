print("===== STUDENT GRADE CLASSIFIER =====")
marks = float(input("Enter student marks (0-100): "))

if marks < 0 or marks > 100:
    print("Invalid marks. Enter marks between 0 and 100.")

elif marks >= 90:
    print("Grade: A")

elif marks >= 75:
    print("Grade: B")

elif marks >= 50:
    print("Grade: C")

else:
    print("Grade: Fail")
