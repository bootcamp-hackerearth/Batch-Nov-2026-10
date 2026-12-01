global_value = 10


def demonstrate_local_scope() -> None:
    local_value = "This variable exists only inside this function."
    print(f"Local scope: {local_value}")


def update_global_scope() -> None:
    global global_value
    global_value += 1
    print(f"Global scope: global_value is now {global_value}.")


def create_counter():
    count = 0

    def increment() -> int:
        nonlocal count
        count += 1
        return count

    return increment


def main() -> None:
    print(f"Global value before update: {global_value}")
    demonstrate_local_scope()
    update_global_scope()

    counter = create_counter()
    print(f"Nonlocal counter: {counter()}")
    print(f"Nonlocal counter: {counter()}")


if __name__ == "__main__":
    main()