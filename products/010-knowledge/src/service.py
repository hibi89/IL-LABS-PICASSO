"""Thin, trusted command dispatcher. No role/organisation accepted on business requests."""
import secrets
import time
from . import accounts, continuity, editions, evidence
from .accounts import IDLE, public_profile, role
from .contract import Fault
from .vault import Vault


def noop(name, tx):
    pass


class Service:
    def __init__(self, home):
        self.vault = Vault(home)
        self.session = None
        self._checkpoint = noop  # In-process fault injection point. No wire or env control.
        self.clock = time.monotonic

    def _actor(self, tx, token, touch):
        item = self.session
        tick = self.clock()
        if (not item or not isinstance(token, str) or not secrets.compare_digest(item["token"], token)
                or not tx.s or tx.s["locked"] or item["generation"] != tx.s["generation"]
                or tick - item["activity"] >= IDLE):
            raise Fault("EXPIRED", "보호 화면을 잠갔습니다. 다시 로그인하세요.", 401)
        actor = tx.s["users"].get(item["id"])
        if not actor or not actor["enabled"]:
            raise Fault("EXPIRED", "다시 로그인하세요.", 401)
        if touch:
            item["activity"] = tick
        return actor

    def execute(self, op, payload, token=""):
        if not isinstance(payload, dict):
            raise Fault("FORMAT", "요청 형식이 잘못되었습니다.", 400)
        clear = False
        with self.vault.mutex:
            with self.vault.session() as tx:
                if op == "state":
                    return {"state": "NEW" if not tx.s else "LOCKED" if tx.s["locked"] else "READY"}
                if op == "setup":
                    return accounts.setup(tx, payload)
                if op == "unlock":
                    result = continuity.unlock(tx, payload)
                elif op == "login":
                    actor = accounts.login(tx, payload, time.time())
                    if isinstance(actor, Fault):
                        result = actor
                    else:
                        current = dict(id=actor["id"], generation=tx.s["generation"],
                                       activity=self.clock(), token=secrets.token_hex(32))
                        result = {"token": current["token"], "profile": public_profile(tx.s, actor)}
                elif op == "restore" and not tx.s:
                    return continuity.restore(tx, None, payload, self._checkpoint)
                else:
                    actor = self._actor(tx, token, op != "pulse")
                    result = self.dispatch(op, tx, actor, payload)
                    clear = (op in ("logout", "terminate", "password") or
                             (op == "restore" and result.get("status") == "LOCKED"))
            if isinstance(result, Fault):
                raise result
            if op == "login":
                self.session = current
            if clear:
                self.session = None
            return result

    def dispatch(self, op, tx, actor, payload):
        if op in ("pulse", "keep"):
            return {"valid": True}
        if op in ("logout", "terminate"):
            if op == "terminate":
                role(actor, "operator")
            tx.s["generation"] = secrets.token_hex(12)
            tx.log(op.upper(), actor["id"])
            return {"status": "LOGOUT"}
        if op in ("review", "save", "restore"):
            handler = {"review": editions.decide_request, "save": evidence.save,
                       "restore": continuity.restore}[op]
            return handler(tx, actor, payload, self._checkpoint)
        simple = {"admin": accounts.admin, "queue": editions.queue, "members": accounts.members,
                  "grants": accounts.grants}
        if op in simple:
            return simple[op](tx, actor)
        routes = {
            "preview": editions.preview, "submit": editions.submit, "detail": editions.detail,
            "search": evidence.search, "suggest": evidence.suggest, "original": evidence.original,
            "records": evidence.records, "reopen": evidence.reopen, "citation": evidence.citation,
            "password": accounts.change_secret, "access": accounts.access, "authorize": accounts.authorize,
            "create_media": continuity.create_media, "verify_media": continuity.verify_media,
        }
        if op not in routes:
            raise Fault()
        return routes[op](tx, actor, payload)
