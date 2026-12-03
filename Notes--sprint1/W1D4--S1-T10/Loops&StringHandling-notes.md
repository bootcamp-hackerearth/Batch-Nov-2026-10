Loops & String Handling - Python Notes

A loop is used to execute a block of code repeatedly until a particular condition is satisfied or the sequence is completed.

Instead of writing the same statements multiple times, we can use loops to repeat the task.

Python mainly provides two types of loops:
- for loop
- while loop

for Loop

A for loop is used to iterate over a sequence such as a string, list, tuple or range.

Example:

```python
for i in range(5):
    print(i)
```

Output:
```text
0
1
2
3
4
```

Here, the loop executes 5 times, starting from 0 and ending at 4.

range()

The range() function generates a sequence of numbers.

Syntax:

```python
range(start, stop, step)
```

- start - Starting value (default is 0)
- stop - Ending limit (not included)
- step - Difference between each number (default is 1)

Examples:

```python
range(5)        # 0, 1, 2, 3, 4
range(1, 6)     # 1, 2, 3, 4, 5
range(1, 10, 2) # 1, 3, 5, 7, 9
```

Note: The stop value is always excluded.

For Loop with a String

A for loop can iterate through each character of a string.

```python
name = "Python"

for char in name:
    print(char)
```

Output:

```text
P
y
t
h
o
n
```

For Loop with a List

We can also iterate through elements in a list.

```python
fruits = ["apple", "banana", "mango"]

for fruit in fruits:
    print(fruit)
```

While Loop

A while loop executes a block of code as long as the given condition is True.

Example:

```python
count = 1

while count <= 5:
    print(count)
    count += 1
```

Output:

```text
1
2
3
4
5
```

Here, the loop continues while count is less than or equal to 5.

Once count becomes 6, the condition becomes False and the loop stops.

for Loop vs while Loop

for loop:
Used when iterating through a sequence or when the number of iterations is known.

while loop:
Used when repetition depends on a condition and the number of iterations may not be known beforehand.

Infinite Loop

An infinite loop occurs when the loop condition never becomes False.

Example:

```python
while True:
    print("Hello")
```

This loop continues forever unless it is interrupted or stopped using a break statement.

Be careful when using while loops. Make sure the condition can eventually become False when an infinite loop is not intended.

break Statement

The break statement immediately terminates the loop, even if the loop condition is still True.

Example:

```python
for i in range(1, 6):
    if i == 3:
        break
    print(i)
```

Output:

```text
1
2
```

When i becomes 3, the break statement stops the loop.

continue Statement

The continue statement skips the current iteration and moves to the next iteration.

Example:

```python
for i in range(1, 6):
    if i == 3:
        continue
    print(i)
```

Output:

```text
1
2
4
5
```

When i becomes 3, that iteration is skipped.

break vs continue

break:
Completely terminates the loop.

continue:
Skips only the current iteration and continues with the next one.

pass Statement

The pass statement does nothing. It is used as a placeholder when a statement is required syntactically but we have not written the actual code yet.

Example:

```python
for i in range(5):
    if i == 3:
        pass
    print(i)
```

Nested Loops

A loop inside another loop is called a nested loop.

Example:

```python
for i in range(1, 4):
    for j in range(1, 3):
        print(i, j)
```

Output:

```text
1 1
1 2
2 1
2 2
3 1
3 2
```

The inner loop completes all its iterations for every single iteration of the outer loop.

Loop with else

Python allows us to use an else block with for and while loops.

The else block executes when the loop finishes normally, without being terminated by break.

Example:

```python
for i in range(3):
    print(i)
else:
    print("Loop completed")
```

Output:

```text
0
1
2
Loop completed
```

If the loop is terminated using break, the else block is skipped.

Common Loop Examples

Printing even numbers:

```python
for i in range(2, 11, 2):
    print(i)
```

Printing numbers in reverse:

```python
for i in range(5, 0, -1):
    print(i)
```

Finding the sum of numbers:

```python
total = 0

for i in range(1, 6):
    total += i

print(total)
```

Output:

```text
15
```

Here, total stores the accumulated sum during each iteration.


STRING HANDLING

String

A string is a sequence of characters enclosed within single quotes, double quotes or triple quotes.

Example:

```python
name = "Python"
message = 'Hello World'
```

Strings are immutable, which means we cannot directly modify individual characters after creating a string.

String Indexing

Indexing is used to access individual characters in a string.

Example:

```python
word = "Python"

print(word[0])
print(word[1])
```

Output:

```text
P
y
```

Positive indexing starts from 0.

P  y  t  h  o  n

0  1  2  3  4  5

Negative Indexing

Negative indexing is used to access characters from the end of a string.

```python
word = "Python"

print(word[-1])
print(word[-2])
```

Output:

```text
n
o
```

Negative indexing starts from -1.

P   y   t   h   o   n

-6  -5  -4  -3  -2  -1

String Slicing

Slicing is used to extract a portion of a string.

Syntax:

```python
string[start:end:step]
```

- start - Starting index (included)
- end - Ending index (excluded)
- step - Number of positions to move

Example:

```python
word = "Python"

print(word[0:3])
```

Output:

```text
Pyt
```

Other examples:

```python
word[2:5]  # tho
word[:3]   # Pyt
word[3:]   # hon
word[::-1] # nohtyP
```

String Length

The len() function returns the number of characters in a string.

```python
name = "Python"

print(len(name))
```

Output:

```text
6
```

String Concatenation

Concatenation means joining two or more strings together.

We use the + operator.

```python
first_name = "Arun"
last_name = "Kumar"

full_name = first_name + " " + last_name

print(full_name)
```

Output:

```text
Arun Kumar
```

String Repetition

The * operator repeats a string a specified number of times.

```python
word = "Hi "

print(word * 3)
```

Output:

```text
Hi Hi Hi
```

String Methods

Python provides built-in string methods to perform common operations.

upper()

Converts all characters into uppercase.

```python
name = "python"
print(name.upper())
```

Output: PYTHON

lower()

Converts all characters into lowercase.

```python
name = "PYTHON"
print(name.lower())
```

Output: python

capitalize()

Converts the first character to uppercase and the remaining characters to lowercase.

```python
name = "python programming"
print(name.capitalize())
```

Output: Python programming

title()

Converts the first character of each word into uppercase.

```python
message = "hello world"
print(message.title())
```

Output: Hello World

strip()

Removes leading and trailing whitespace.

```python
name = "  Python  "
print(name.strip())
```

Output: Python

lstrip() - Removes leading whitespace.

rstrip() - Removes trailing whitespace.

replace()

Replaces a specified part of a string with another string.

```python
message = "Hello World"

print(message.replace("World", "Python"))
```

Output: Hello Python

split()

Splits a string into a list based on a separator.

```python
sentence = "Python is easy"

words = sentence.split()

print(words)
```

Output:

```text
['Python', 'is', 'easy']
```

join()

Joins elements of an iterable, such as a list of strings, into a single string.

```python
words = ["Python", "is", "easy"]

sentence = " ".join(words)

print(sentence)
```

Output: Python is easy

find()

Returns the index of the first occurrence of a specified substring.

Returns -1 if the substring is not found.

```python
text = "Hello Python"

print(text.find("Python"))
```

Output: 6

count()

Returns the number of occurrences of a specified substring.

```python
text = "banana"

print(text.count("a"))
```

Output: 3

startswith()

Checks whether a string starts with a specified value.

```python
text = "Python Programming"

print(text.startswith("Python"))
```

Output: True

endswith()

Checks whether a string ends with a specified value.

```python
text = "Python Programming"

print(text.endswith("Programming"))
```

Output: True

isalpha()

Returns True if all characters are alphabetic and the string is not empty.

```python
print("Python".isalpha())
```

Output: True

isdigit()

Returns True if all characters are digits and the string is not empty.

```python
print("12345".isdigit())
```

Output: True

isalnum()

Returns True if all characters are alphabetic or numeric and the string is not empty.

```python
print("Python123".isalnum())
```

Output: True


String Immutability

Strings are immutable, which means their individual characters cannot be modified directly.

Example:

```python
name = "Python"
name[0] = "J"
```

This produces a TypeError.

Instead, we can create a new string and assign it to the variable.

```python
name = "Python"
name = "J" + name[1:]

print(name)
```

Output:

```text
Jython
```

String Formatting (f-string)

An f-string allows us to insert variable values directly into a string.

```python
name = "Arun"
age = 22

print(f"My name is {name} and I am {age} years old.")
```

Output:

My name is Arun and I am 22 years old.


IMPORTANT THINGS TO REMEMBER

- A loop is used to repeat a block of code.
- Python provides for and while loops.
- range() generates a sequence of numbers.
- The stop value in range() is excluded.
- break terminates the loop.
- continue skips the current iteration.
- pass acts as a placeholder.
- A nested loop means a loop inside another loop.
- A string is a sequence of characters.
- Strings are immutable.
- Positive indexing starts from 0.
- Negative indexing starts from -1.
- Slicing is used to extract part of a string.
- len() returns the length of a string.
- (+) is used for string concatenation.
- split() converts a string into a list.
- join() combines iterable string elements into a string.
- String methods generally return a new string instead of modifying the original one.
