"""Executable fixtures for the learner-conditioned pilot (Python 3)."""
a = [1, 2]
b = a
a.append(3)
assert a == [1, 2, 3] and b == [1, 2, 3] and a is b
a = [9]
assert a == [9] and b == [1, 2, 3] and a is not b

def append_item(items):
    items.append("added")

caller_list = ["original"]
append_item(caller_list)
assert caller_list == ["original", "added"]

def rebind_parameter(items):
    items = ["local replacement"]
    assert items == ["local replacement"]

caller_list_2 = ["caller value"]
rebind_parameter(caller_list_2)
assert caller_list_2 == ["caller value"]

print("Profile A: alias mutation and rebinding verified.")
print("Profile B: parameter mutation and local rebinding verified.")
