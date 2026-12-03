# Demonstrating Variable Scope

# 1. Global Scope
count = 0

def increase_count():
    global count
    count = count + 1
    print("Inside global function:", count)

increase_count()
increase_count()

print("Global count:", count)


# 2. Local Scope
def display_message():
    message = "This is a local variable"
    print(message)

display_message()


# 3. Nonlocal Scope
def outer_function():
    message = "Original message"

    def inner_function():
        nonlocal message
        message = "Updated message"

    inner_function()

    print("Nonlocal message:", message)

outer_function()