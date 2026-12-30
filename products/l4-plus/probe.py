"""Local design probe. Only fixed, in-memory primitives. No downloaded code."""
import json
import sys
from copy import deepcopy

OPS = {
    "trim": lambda rows: [s.strip() for s in rows],
    "unique": lambda rows: list(dict.fromkeys(rows)),
    "normalize": lambda rows: [s.casefold() for s in rows],
}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


class Host:
    def __init__(self):
        self.catalog, self.active, self.receipts = {}, {}, {}

    def register(self, app):
        key = app["id"]
        check(key not in self.catalog, "version conflict")
        check(app["parent"] is None or app["parent"] in self.catalog, "missing parent")
        check(app["license"] == "synthetic-only", "review license")
        check(0 < len(app["steps"]) <= 8 and all(x in OPS for x in app["steps"]), "unsupported")
        self.catalog[key] = deepcopy(app)

    def attach(self, key, allowed):
        app = self.catalog[key]
        check(set(app["needs"]) <= set(allowed), "permission denied")
        self.active[app["goal"]] = key

    def detach(self, goal):
        self.active.pop(goal, None)

    def run(self, goal, rows, token):
        key = self.active.get(goal)
        check(key is not None, "no active app")
        check(isinstance(rows, list) and len(rows) <= 100 and
              all(isinstance(x, str) and len(x) <= 256 for x in rows), "review input")
        signature = (key, tuple(rows))
        if token in self.receipts:
            previous, answer = self.receipts[token]
            check(previous == signature, "request changed")
            return deepcopy(answer)
        result = rows[:]
        for step in self.catalog[key]["steps"]:
            result = OPS[step](result)
        answer = dict(app=key, output=result)
        self.receipts[token] = (signature, deepcopy(answer))
        return answer


def demo():
    source, guest = Host(), Host()
    original = dict(id="labels@1", parent=None, license="synthetic-only",
                    goal="clean-labels", needs=["memory"], steps=["trim", "unique"])
    source.register(original)
    goal = original["goal"]
    rows = [" A ", "A", "a", "B"]
    # The transfer includes only the manifest, never grants or receipts.
    guest.register(json.loads(json.dumps(source.catalog[original["id"]])))
    events = []

    def expect(reason, fn):
        try:
            fn()
        except ValueError as exc:
            check(str(exc) == reason, str(exc))
            events.append(reason)
        else:
            raise RuntimeError(reason)

    expect("no active app", lambda: guest.run(goal, rows, "a"))
    expect("permission denied", lambda: guest.attach(original["id"], []))
    for host in [source, guest]:
        host.attach(original["id"], ["memory"])
        check(host.run(goal, rows, "a")["output"] == ["A", "a", "B"], "baseline")
    events.append("same baseline on two instances")
    fork = dict(original, id="community@1", parent=original["id"],
                steps=["trim", "normalize", "unique"])
    guest.register(fork)
    source.register(json.loads(json.dumps(guest.catalog[fork["id"]])))
    expect("version conflict", lambda: source.register(fork))
    expect("missing parent", lambda: source.register(dict(fork, id="x", parent="missing")))
    expect("review license", lambda: source.register(dict(fork, id="x", license="unknown")))
    expect("unsupported", lambda: source.register(dict(fork, id="x", steps=["network"])))
    check(source.active[goal] == original["id"], "silent upgrade")
    source.attach(fork["id"], ["memory"])
    expect("request changed", lambda: source.run(goal, rows, "a"))
    revised = source.run(goal, rows, "b")
    check(revised["output"] == ["a", "b"], "fork")
    check(source.run(goal, rows, "b") == revised and len(source.receipts) == 2, "retry")
    expect("request changed", lambda: source.run(goal, ["different"], "b"))
    expect("review input", lambda: source.run(goal, [None], "c"))
    source.attach(original["id"], ["memory"])
    check(source.run(goal, rows, "d")["output"] == ["A", "a", "B"], "rollback")
    source.detach(goal)
    expect("no active app", lambda: source.run(goal, rows, "d"))
    return dict(scope="single process, synthetic", checks=events, fork=revised,
                rollback=True, detached=True)


if __name__ == "__main__":
    print(json.dumps(demo(), ensure_ascii=False, indent=2))
