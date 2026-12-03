# String Utilities

# 1. Palindrome Check
text = input("Enter a word: ")
cleaned_text = text.lower().replace(" ", "")

if cleaned_text == cleaned_text[::-1]:
    print("It is a palindrome.")
else:
    print("It is not a palindrome.")


# 2. Word Count of a sentence
sentence = input("\nEnter a sentence: ")
words = sentence.split()
print("Word count:", len(words))