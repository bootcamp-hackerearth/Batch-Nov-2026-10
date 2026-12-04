from collections import Counter

text = "banana"

character_count = Counter(text)

print("Original text:", text)
print("Character counts:")

for character, count in character_count.items():
    print(character, ":", count)