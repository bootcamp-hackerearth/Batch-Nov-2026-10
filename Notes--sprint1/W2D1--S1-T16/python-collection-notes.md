# Lists, Tuples, Sets & Dictionaries

List

A list is a collection used to store multiple values in a single variable.

A list is ordered, changeable and allows duplicate values.

We use square brackets `[]` to create a list.

Example:

```python
fruits = ["apple", "banana", "orange"]

print(fruits)
```

Accessing List Items

We can access list items using their index.

Indexing starts from 0.

Example:

```python
fruits = ["apple", "banana", "orange"]

print(fruits[0])
print(fruits[1])
```

Output:
```text
apple
banana
```

Negative Indexing

Negative indexing is used to access items from the end of a list.

- `-1` means the last item.
- `-2` means the second-last item.

Example:

```python
fruits = ["apple", "banana", "orange"]

print(fruits[-1])
```

Output:
```text
orange
```

List Slicing

Slicing is used to get a particular portion of a list.

Syntax:

```python
list[start:end]
```

The end index is not included.

Example:

```python
numbers = [10, 20, 30, 40, 50]

print(numbers[1:4])
```

Output:
```text
[20, 30, 40]
```

Changing List Items

Lists are mutable, which means we can change their values after creation.

Example:

```python
fruits = ["apple", "banana", "orange"]

fruits[1] = "mango"

print(fruits)
```

Output:
```text
['apple', 'mango', 'orange']
```

Adding Items to a List

append()

Adds an item to the end of the list.

```python
fruits = ["apple", "banana"]

fruits.append("orange")
```

insert()

Adds an item at a specific position.

```python
fruits = ["apple", "banana"]

fruits.insert(1, "orange")
```

extend()

Adds multiple items from another iterable to the list.

```python
fruits = ["apple", "banana"]

fruits.extend(["orange", "mango"])
```

Removing Items from a List

remove()

Removes the first matching value.

```python
fruits = ["apple", "banana", "orange"]

fruits.remove("banana")
```

pop()

Removes an item using its index.

If no index is provided, it removes the last item.

```python
fruits = ["apple", "banana", "orange"]

fruits.pop()
```

del

Deletes an item or a complete list.

```python
fruits = ["apple", "banana", "orange"]

del fruits[0]
```

clear()

Removes all items but keeps the list itself.

```python
fruits = ["apple", "banana"]

fruits.clear()
```

Other Useful List Methods

len()

Returns the number of items in a list.

```python
numbers = [10, 20, 30]

print(len(numbers))
```

sort()

Sorts the list in ascending order by default.

```python
numbers = [4, 2, 5, 1]

numbers.sort()
```

reverse()

Reverses the order of items.

```python
numbers = [1, 2, 3]

numbers.reverse()
```

count()

Returns how many times a value appears.

```python
numbers = [1, 2, 2, 3]

print(numbers.count(2))
```

index()

Returns the index of the first matching value.

```python
numbers = [10, 20, 30]

print(numbers.index(20))
```

List Comprehension

A shorter way to create a new list using an existing iterable.

```python
numbers = [1, 2, 3, 4]

squares = [number * number for number in numbers]
```

---

Tuple

A tuple is a collection used to store multiple values in a single variable.

A tuple is ordered and allows duplicate values.

Unlike lists, tuples are immutable, which means we cannot change their items after creation.

We use parentheses `()` to create a tuple.

Example:

```python
fruits = ("apple", "banana", "orange")

print(fruits)
```

Accessing Tuple Items

We can access tuple items using their index, just like lists.

```python
fruits = ("apple", "banana", "orange")

print(fruits[0])
print(fruits[-1])
```

Tuple Slicing

We can use slicing to access a portion of a tuple.

```python
numbers = (10, 20, 30, 40, 50)

print(numbers[1:4])
```

Output:
```text
(20, 30, 40)
```

Tuple Immutability

Tuples cannot be modified after creation.

Example:

```python
numbers = (10, 20, 30)

numbers[0] = 100
```

This causes a TypeError because tuple items cannot be changed.

Creating a Tuple with One Item

A comma is required when creating a tuple with only one item.

```python
single = (10,)
```

Without the comma, Python treats it as a normal value inside parentheses.

Tuple Methods

count()

Returns how many times a value appears.

```python
numbers = (10, 20, 20, 30)

print(numbers.count(20))
```

index()

Returns the index of the first matching value.

```python
numbers = (10, 20, 30)

print(numbers.index(20))
```

Tuple Unpacking

Tuple unpacking means assigning tuple values to separate variables.

```python
person = ("Arun", 22, "India")

name, age, country = person

print(name)
print(age)
print(country)
```

Here, each value is assigned to its corresponding variable.

---

Set

A set is a collection used to store unique values.

A set does not allow duplicate values.

Sets are unordered, so we cannot access items using indexes.

We use curly brackets `{}` to create a set.

Example:

```python
numbers = {10, 20, 30, 40}

print(numbers)
```

Duplicate Values in Sets

If we add duplicate values, Python keeps only one copy.

```python
numbers = {10, 20, 20, 30, 30}

print(numbers)
```

The set contains only unique values.

Adding Items to a Set

add()

Adds one item to a set.

```python
numbers = {10, 20, 30}

numbers.add(40)
```

update()

Adds multiple items from another iterable.

```python
numbers = {10, 20}

numbers.update([30, 40, 50])
```

Removing Items from a Set

remove()

Removes a particular item.

If the item does not exist, it raises a KeyError.

```python
numbers = {10, 20, 30}

numbers.remove(20)
```

discard()

Removes an item if it exists.

If the item does not exist, it does not raise an error.

```python
numbers = {10, 20, 30}

numbers.discard(50)
```

pop()

Removes and returns an arbitrary item from the set.

```python
numbers = {10, 20, 30}

numbers.pop()
```

clear()

Removes all items from the set.

```python
numbers = {10, 20, 30}

numbers.clear()
```

Set Operations

Union

Combines items from two sets.

Duplicate values are included only once.

We use the `|` operator or `union()` method.

```python
a = {1, 2, 3}
b = {3, 4, 5}

print(a | b)
```

Output:
```text
{1, 2, 3, 4, 5}
```

Intersection

Returns only the common items between two sets.

We use the `&` operator or `intersection()` method.

```python
a = {1, 2, 3}
b = {3, 4, 5}

print(a & b)
```

Output:
```text
{3}
```

Difference

Returns items that are present in the first set but not in the second set.

We use the `-` operator or `difference()` method.

```python
a = {1, 2, 3}
b = {2, 3, 4}

print(a - b)
```

Output:
```text
{1}
```

Symmetric Difference

Returns items that are present in either set, but not in both.

We use the `^` operator or `symmetric_difference()` method.

```python
a = {1, 2, 3}
b = {2, 3, 4}

print(a ^ b)
```

Output:
```text
{1, 4}
```

Creating an Empty Set

To create an empty set, we use `set()`.

```python
empty_set = set()
```

Using `{}` creates an empty dictionary, not an empty set.

Set Comprehension

A shorter way to create a set.

```python
numbers = [1, 2, 2, 3, 3, 4]

unique_numbers = {number for number in numbers}
```

---

Dictionary

A dictionary is a collection used to store data in key-value pairs.

Each item contains a key and its corresponding value.

A dictionary is ordered, changeable and does not allow duplicate keys.

We use curly brackets `{}` with key-value pairs to create a dictionary.

Example:

```python
student = {
    "name": "Arun",
    "age": 22,
    "course": "Python"
}

print(student)
```

Accessing Dictionary Values

We can access values using their keys.

```python
student = {
    "name": "Arun",
    "age": 22
}

print(student["name"])
```

Output:
```text
Arun
```

Using get()

The get() method also returns the value associated with a key.

If the key does not exist, it returns None by default instead of raising a KeyError.

```python
print(student.get("age"))
print(student.get("city"))
```

Adding Items to a Dictionary

We can add a new key-value pair by assigning a value to a new key.

```python
student = {"name": "Arun"}

student["age"] = 22
```

Changing Dictionary Values

We can update an existing value using its key.

```python
student = {
    "name": "Arun",
    "age": 22
}

student["age"] = 23
```

Removing Items from a Dictionary

pop()

Removes the specified key and returns its value.

```python
student = {
    "name": "Arun",
    "age": 22
}

student.pop("age")
```

popitem()

Removes and returns the last inserted key-value pair.

```python
student.popitem()
```

del

Deletes a particular key-value pair.

```python
del student["name"]
```

clear()

Removes all items from the dictionary.

```python
student.clear()
```

Useful Dictionary Methods

keys()

Returns all keys in the dictionary.

```python
student.keys()
```

values()

Returns all values in the dictionary.

```python
student.values()
```

items()

Returns all key-value pairs.

```python
student.items()
```

update()

Adds new key-value pairs or updates existing ones.

```python
student.update({"age": 23, "city": "Chennai"})
```

Looping Through a Dictionary

We can use a for loop to access dictionary keys.

```python
student = {
    "name": "Arun",
    "age": 22
}

for key in student:
    print(key)
```

To access both keys and values, we use items().

```python
for key, value in student.items():
    print(key, value)
```

Dictionary Comprehension

A shorter way to create a dictionary.

```python
numbers = [1, 2, 3, 4]

squares = {number: number * number for number in numbers}
```

---

Important Differences

List
Ordered collection.
Allows duplicate values.
Mutable (can be changed).
Uses square brackets `[]`.

Tuple
Ordered collection.
Allows duplicate values.
Immutable (cannot be changed).
Uses parentheses `()`.

Set
Unordered collection.
Does not allow duplicate values.
Mutable (items can be added or removed).
Uses curly brackets `{}`.

Dictionary
Stores data as key-value pairs.
Keys must be unique.
Mutable (can be changed).
Uses curly brackets `{}` with key-value pairs.

Important Things to Remember

- List and tuple both maintain order and allow duplicates.

- Lists are mutable, but tuples are immutable.

- Sets store only unique values and do not support indexing.

- Dictionaries store data using key-value pairs.

- Dictionary keys must be unique.

- append() adds one item to a list.

- extend() adds multiple items to a list.

- add() adds one item to a set.

- update() can add multiple items to a set or dictionary.

- remove() raises an error if the requested item does not exist in a set.

- discard() does not raise an error if the requested item does not exist in a set.

- Use set() to create an empty set.

- Use {} to create an empty dictionary.
