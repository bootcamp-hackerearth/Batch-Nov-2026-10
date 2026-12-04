from collections import Counter
import re

# Open and read the text file
with open("sample.txt", "r", encoding="utf-8") as file:
    text = file.read()

# Convert text to lowercase
text = text.lower()

# Extract words and ignore punctuation
words = re.findall(r"\b[a-z]+\b", text)

# Count word frequencies
word_count = Counter(words)

# Display the 10 most frequent words
print("Top 10 most frequent words:")

for word, count in word_count.most_common(10):
    print(f"{word}: {count}")