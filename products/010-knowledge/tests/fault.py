"""Kill only this temporary test process inside a real SQLite transaction."""
import json
import os
from pathlib import Path
import sys

from src.accept import HTTP


def child():
    request=json.load(sys.stdin)
    root=Path(request["folder"])
    assert (root.parent / "disposable").is_file()
    runner=HTTP(root,request["roster"])
    runner.as_user(request["actor"])
    def checkpoint(name, tx):
        if name == request["stage"]:
            # Low cache and a large write exercise rollback of flushed pages too.
            tx.db.execute("PRAGMA cache_size=5")
            tx.db.execute("INSERT INTO objects VALUES ('probe','disposable',zeroblob(786432))")
            os._exit(83)
    runner.service._checkpoint=checkpoint
    runner.call(request["operation"], **request["payload"])
    raise AssertionError("checkpoint was not reached")


if __name__=="__main__":
    child()
