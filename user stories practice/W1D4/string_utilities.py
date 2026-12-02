def is_palindrome(text: str) -> bool:
    normalized = "".join(character.casefold() for character in text if character.isalnum())
    return normalized == normalized[::-1]


def count_words(text: str) -> int:
    return len(text.split())


def to_title_case(text: str) -> str:
    return text.title()


def main() -> None:
    text = input("Enter a string: ")
    print(f"Palindrome: {is_palindrome(text)}")
    print(f"Word count: {count_words(text)}")
    print(f"Title case: {to_title_case(text)}")


if __name__ == "__main__":
    main()
