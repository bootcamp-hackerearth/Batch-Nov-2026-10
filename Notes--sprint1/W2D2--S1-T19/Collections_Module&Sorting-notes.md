# Collections Module & Sorting

Collections Module

The collections module is a built-in Python module.

It provides special data structures and tools that make working with collections easier.

We can use it by importing the collections module or specific classes from it.

Example:

```python
import collections
```

- Counter

Counter is used to count how many times each item appears in a collection.

It stores items as dictionary keys and their counts as values.

Example:

```python
from collections import Counter

fruits = ["apple", "banana", "apple", "orange", "banana", "apple"]

result = Counter(fruits)

print(result)
```

Output:

```text
Counter({'apple': 3, 'banana': 2, 'orange': 1})
```

Here,
apple appears 3 times.
banana appears 2 times.
orange appears 1 time.

Accessing Counter Values

We can access the count of an item using its key.

```python
from collections import Counter

numbers = [1, 2, 2, 3, 3, 3]

count = Counter(numbers)

print(count[2])
```

Output:

```text
2
```

- most_common()

Returns items based on their frequency, starting with the most frequent item.

```python
from collections import Counter

numbers = [1, 2, 2, 3, 3, 3]

count = Counter(numbers)

print(count.most_common(2))
```

Output:

```text
[(3, 3), (2, 2)]
```

Here, most_common(2) returns the two most frequent items with their counts.

- defaultdict

defaultdict is similar to a normal dictionary.

The main difference is that it automatically creates a default value when we access a missing key.

Example:

```python
from collections import defaultdict

marks = defaultdict(int)

marks["Math"] += 10
marks["Science"] += 20

print(marks)
```

Output:

```text
defaultdict(<class 'int'>, {'Math': 10, 'Science': 20})
```

Here,
int creates a default value of 0.
So, we can increase the value without first checking whether the key exists.

Example using list:

```python
from collections import defaultdict

students = defaultdict(list)

students["Class A"].append("Arun")
students["Class A"].append("Rahul")
students["Class B"].append("Sam")

print(students)
```

Here, list creates an empty list automatically for a new key.

defaultdict is useful when we need to group or collect multiple values under different keys.

- deque

deque means Double-Ended Queue.

It is a collection that allows us to add and remove items from both ends efficiently.

Example:

```python
from collections import deque

numbers = deque([10, 20, 30])

numbers.append(40)
numbers.appendleft(5)

print(numbers)
```

Output:

```text
deque([5, 10, 20, 30, 40])
```

Adding Items

- append()

Adds an item to the right side.

```python
numbers.append(50)
```

- appendleft()

Adds an item to the left side.

```python
numbers.appendleft(5)
```

Removing Items

- pop()

Removes an item from the right side.

```python
numbers.pop()
```

- popleft()

Removes an item from the left side.

```python
numbers.popleft()
```

deque is useful when we need to add or remove items from both ends of a collection.

- namedtuple

namedtuple creates a tuple whose values can also be accessed using names.

Normally, tuple values are accessed using indexes.

With namedtuple, we can access them using meaningful field names.

Example:

```python
from collections import namedtuple

Student = namedtuple("Student", ["name", "age"])

s1 = Student("Arun", 22)

print(s1.name)
print(s1.age)
```

Output:

```text
Arun
22
```

Here, name and age are field names.

The values can be accessed using either indexes or field names.

---

- Sorting

Sorting means arranging items in a particular order.

Usually, we sort values in ascending or descending order.

Ascending Order

Arranges values from smallest to largest.

Example:

```python
numbers = [5, 2, 8, 1, 3]

numbers.sort()

print(numbers)
```

Output:

```text
[1, 2, 3, 5, 8]
```

Descending Order

Arranges values from largest to smallest.

We use reverse=True to sort in descending order.

```python
numbers = [5, 2, 8, 1, 3]

numbers.sort(reverse=True)

print(numbers)
```

Output:

```text
[8, 5, 3, 2, 1]
```

- sort()

sort() is a list method.

It sorts the original list directly.

Example:

```python
numbers = [4, 2, 5, 1]

numbers.sort()

print(numbers)
```

The original list itself gets modified.

- sorted()

sorted() is a built-in Python function.

It returns a new sorted list without changing the original collection.

Example:

```python
numbers = [4, 2, 5, 1]

result = sorted(numbers)

print(result)
print(numbers)
```

Output:

```text
[1, 2, 4, 5]
[4, 2, 5, 1]
```

Here, the original list remains unchanged.

sort() vs sorted()

- sort() is used only with lists.

- sort() modifies the original list.

- sorted() works with different iterables such as lists, tuples, sets and strings.

- sorted() returns a new sorted list.

Sorting Strings

We can sort strings alphabetically.

Example:

```python
names = ["Sam", "Arun", "Rahul", "Bala"]

names.sort()

print(names)
```

Output:

```text
['Arun', 'Bala', 'Rahul', 'Sam']
```

Sorting in Reverse Order

```python
names = ["Sam", "Arun", "Rahul", "Bala"]

result = sorted(names, reverse=True)

print(result)
```

- Sorting with key

The key parameter allows us to decide how Python should compare items while sorting.

Example:

```python
names = ["Arun", "Rahul", "Christopher", "Sam"]

result = sorted(names, key=len)

print(result)
```

Output:

```text
['Sam', 'Arun', 'Rahul', 'Christopher']
```

Here, len tells Python to sort the names based on their length.

Sorting by Length in Descending Order

```python
names = ["Arun", "Rahul", "Christopher", "Sam"]

result = sorted(names, key=len, reverse=True)

print(result)
```

- Sorting with a Lambda Function

We can use lambda when we need a small custom sorting rule.

Example:

```python
students = [
    ("Arun", 85),
    ("Rahul", 92),
    ("Sam", 75)
]

result = sorted(students, key=lambda student: student[1])

print(result)
```

Output:

```text
[('Sam', 75), ('Arun', 85), ('Rahul', 92)]
```

Here,
student[1] refers to the marks.
Python sorts the students based on their marks.

- Sorting Dictionary Items

We can sort dictionary items using sorted().

Example:

```python
marks = {
    "Arun": 85,
    "Rahul": 92,
    "Sam": 75
}

result = sorted(marks.items(), key=lambda item: item[1])

print(result)
```

Output:

```text
[('Sam', 75), ('Arun', 85), ('Rahul', 92)]
```

Here,
items() gives us key-value pairs.
item[1] refers to the value.
Python sorts the dictionary items based on the marks.

- Sorting a Dictionary by Keys

```python
marks = {
    "Rahul": 92,
    "Arun": 85,
    "Sam": 75
}

result = dict(sorted(marks.items()))

print(result)
```

The dictionary items are arranged based on their keys.

---

- Important Things to Remember

- collections is a built-in Python module.

- Counter is used to count the frequency of items.

- most_common() returns the most frequent items.

- defaultdict automatically provides a default value for missing keys.

- deque allows adding and removing items from both ends.

- namedtuple allows accessing tuple values using field names.

- Sorting means arranging values in a particular order.

- Ascending order means smallest to largest.

- Descending order means largest to smallest.

- sort() modifies the original list.

- sorted() returns a new sorted list.

- reverse=True is used for descending order.

- key is used to define how items should be compared during sorting.

lambda is useful when we need a short custom sorting rule.
