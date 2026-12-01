# Part 1: local vs global
x = 10                      # global variable

def show():
    y = 5                   # local variable (only exists inside this function)
    print("Inside function:", x, y)

show()
print("Outside function:", x)
# print(y)                  # remove the # to see an error: y doesn't exist out here


# Part 2: changing a global with "global"
score = 0

def add_point():
    global score            # tells Python: use the global score, don't make a new one
    score = score + 1

add_point()
add_point()
print("Score:", score)      # 2


# Part 3: "nonlocal" (a function inside a function)
def outer():
    count = 0

    def inner():
        nonlocal count      # tells Python: use outer's count
        count = count + 1

    inner()
    inner()
    print("Count:", count)  # 2

outer()