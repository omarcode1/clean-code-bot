# messy demo: vague names, no types, no docstrings, weak structure

x = 1


def f(a, b):
    s = 0
    for i in range(a):
        s += b
    d = {}
    d["sum"] = s
    d["flag"] = s > 10
    return d


def g():
    return f(3, 2)


print(g())
