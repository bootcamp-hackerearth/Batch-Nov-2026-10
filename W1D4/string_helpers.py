def is_palindrome(text):
    cleaned = "".join(ch.lower() for ch in text if ch.isalnum())
    return cleaned == cleaned[::-1]


def word_count(text):
    return len(text.split())


def to_title_case(text):
    return " ".join(word.capitalize() for word in text.split())


if __name__ == "__main__":
    print(is_palindrome("A man, a plan, a canal: Panama"))  
    print(is_palindrome("hello"))                            
    print(word_count("  the quick  brown fox "))             
    print(to_title_case("hello wORLD from python"))          