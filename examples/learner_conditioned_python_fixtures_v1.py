"""Executable fixtures for the learner-conditioned pilot (Python 3).

Run normally and with optimization:
    python examples/learner_conditioned_python_fixtures_v1.py
    python -O examples/learner_conditioned_python_fixtures_v1.py

Checks use explicit exceptions rather than assert, so validation remains active
when Python optimization removes assert statements.
"""

def check(condition, message):
    if not condition:
        raise RuntimeError(f"Fixture check failed: {message}")


a = [1, 2]
b = a
a.append(3)
check(a == [1, 2, 3], "a reflects in-place append")
check(b == [1, 2, 3], "b observes mutation through the shared object")
check(a is b, "a and b initially alias the same list")

a = [9]
check(a == [9], "a is rebound to a new list")
check(b == [1, 2, 3], "b remains bound to the original list")
check(a is not b, "a and b no longer refer to the same list")


def append_item(items):
    items.append("added")


caller_list = ["original"]
append_item(caller_list)
check(
    caller_list == ["original", "added"],
    "mutation through the parameter is visible to the caller",
)


def rebind_parameter(items):
    items = ["local replacement"]
    check(items == ["local replacement"], "local parameter was rebound")


caller_list_2 = ["caller value"]
rebind_parameter(caller_list_2)
check(
    caller_list_2 == ["caller value"],
    "rebinding the local parameter does not replace the caller's binding",
)

print("PASS: alias mutation and rebinding.")
print("PASS: function-parameter mutation and local rebinding.")
