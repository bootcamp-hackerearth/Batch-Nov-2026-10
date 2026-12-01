# --- Basic list operations ---
fruits = ["apple", "banana"]
fruits.append("cherry")              # Add to end
fruits.insert(1, "mango")            # Insert at index 1
fruits.extend(["orange", "grape"])   # Add multiple items
removed = fruits.pop()               # Remove and return last item
fruits.remove("banana")              # Remove first matching value
fruits.sort()                        

print("Fruits:", fruits)
print("Popped item:", removed)
print("Slice [1:3]:", fruits[1:3])

# --- Reference vs. shallow copy vs. deep copy ---
original = [[1, 2], [3, 4]]

alias_ref = original                 # Same list object in memory
shallow_copy = original.copy()       # New outer list, shared inner lists
import copy
deep_copy = copy.deepcopy(original)  # Independent outer and inner lists

alias_ref.append([5, 6])
shallow_copy[0].append(99)

print("\nAfter modifying alias_ref and shallow_copy[0]:")
print("original:    ", original)      # Affected by both alias and inner list mutation
print("alias_ref:   ", alias_ref)     # Identical to original
print("shallow_copy:", shallow_copy)  # Does not have [5, 6], but inner list changed
print("deep_copy:   ", deep_copy)     # Completely unaffected