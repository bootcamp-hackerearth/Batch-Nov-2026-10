counter = 0 

def read_global() -> int:
    """Reading a global variable works without the 'global' keyword."""
    return counter

def increment_global() -> int:
    """Modifying a global variable requires declaring 'global'."""
    global counter
    counter += 1
    return counter

def outer_function() -> None:
    """Demonstrate local and enclosing scopes using 'nonlocal'."""
    message = "start"  # Local to outer_function; enclosing for inner_function
    local_only = 10

    def inner_function() -> None:
        nonlocal message
        local_only = 99  # Creates a new local variable in inner_function
        message = "updated inside inner_function"
        print("Inside inner_function -> local_only:", local_only)
        print("Inside inner_function -> nonlocal message:", message)

    print("Before inner_function -> message:", message, "| local_only:", local_only)
    inner_function()
    print("After inner_function  -> message:", message, "| local_only:", local_only)


print("Initial global counter:", read_global())
print("After increment_global:", increment_global())
print("After second increment:", increment_global())
print("-" * 40)
outer_function()