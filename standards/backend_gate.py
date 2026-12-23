"""IL LABS B2 stage score. Offline, no publishing or evidence certification."""
import json
import sys
from fractions import Fraction
from pathlib import Path


def check(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    check(isinstance(value, str) and value.strip(), "빈 식별자")
    return value.strip()


def assess(doc):
    check(doc["stage"] in ("제작", "본부"), "단계")
    label(doc["revision"])
    reasons = [key for key in ("dependencies", "integration", "critical")
               if doc.get(key) != "통과"]
    scores, ids = {}, set()
    for part in doc["parts"]:
        name = label(part["name"])
        rows = part["checks"]
        check(name not in scores and rows, "파트 중복 또는 비어 있음")
        count = 0
        for row in rows:
            code = label(row["check"])
            check(code not in ids, "항목 중복 " + code)
            ids.add(code)
            status = row["state"]
            check(status in ("통과", "실패", "미확인") and type(row["required"]) is bool, code)
            if status == "통과":
                label(row["evidence"])
                count += 1
            elif status == "실패" or row["required"]:
                reasons.append(code)
        scores[name] = Fraction(100 * count, len(rows))
    check(scores, "빈 판정표")
    mean = sum(scores.values()) / len(scores)
    low = min(scores.values())
    if mean < 95:
        reasons.append("평균 95 미달")
    reasons.extend(k + " 90 미달" for k, v in scores.items() if v < 90)
    return dict(stage=doc["stage"], revision=doc["revision"],
                scores={k: str(v) for k, v in scores.items()},
                average=str(mean), minimum=str(low), blocked=reasons,
                passed=not reasons, stretch=not reasons and mean >= 98 and low >= 95)


def test():
    def sample(counts, size=20):
        return dict(stage="제작", revision="test", dependencies="통과", integration="통과",
                    critical="통과", parts=[
                        dict(name=str(i), checks=[
                            dict(check=f"{i}-{j}", required=j < 10,
                                 state="통과" if j < n else "미확인", evidence=f"e{i}-{j}")
                            for j in range(size)]) for i, n in enumerate(counts)])
    for counts, passed, stretch in [
        ([20, 18], True, False), ([20, 20, 20, 20, 17], False, False),
        ([18, 19], False, False), ([20, 20, 20, 19, 19], True, True),
        ([20, 20, 20, 20, 18], True, False)]:
        r = assess(sample(counts))
        check((r["passed"], r["stretch"]) == (passed, stretch), str(counts))
    check(not assess(sample([949], 999))["passed"], "반올림")
    for key in ("dependencies", "integration", "critical"):
        d = sample([20])
        d[key] = "미확인"
        check(not assess(d)["passed"], key)
    for status in ("실패", "미확인"):
        d = sample([20, 20])
        d["parts"][0]["checks"][0]["state"] = status
        check(not assess(d)["passed"], status)
    for field, value in (("check", "0-1"), ("evidence", "")):
        d = sample([20])
        d["parts"][0]["checks"][0][field] = value
        try:
            assess(d)
        except ValueError:
            continue
        raise AssertionError(field)
    print("B2 PASS 13")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    else:
        result = assess(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["passed"] else 1)
