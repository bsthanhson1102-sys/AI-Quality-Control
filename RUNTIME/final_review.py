"""Offline gate for operator-attested final code reviews. Never executes submitted commands."""
import argparse
import hashlib
import json
from pathlib import Path

from .engine import gate


def _digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        chunk = stream.read(65536)
        if not chunk:
            raise ValueError("empty evidence")
        while chunk:
            h.update(chunk)
            chunk = stream.read(65536)
    return h.hexdigest()


def assess(packet, *, artifact, log, author, primary, fallback, auditor):
    def result(decision, reason, reviewer=None):
        return dict(decision=decision, reason=reason, reviewer=reviewer,
                    provenance="operator-attested; reviewer identities and execution not authenticated")

    roster = [author, primary, fallback, auditor]
    if any(not isinstance(x, str) or not x.strip() or x != x.strip() for x in roster):
        return result("NOT PASS", "invalid reviewer roster")
    if len({x.casefold() for x in roster}) != 4:
        return result("NOT PASS", "reviewer or auditor not independent")
    if not isinstance(packet, dict) or not isinstance(packet.get("attempts"), list):
        return result("NOT PASS", "invalid review packet")
    attempts = packet["attempts"]
    if not attempts:
        return result("BLOCKED", "missing primary review")
    if len(attempts) > 2 or any(not isinstance(a, dict) for a in attempts):
        return result("NOT PASS", "invalid attempt sequence")

    first = attempts[0]
    if first.get("reviewer") != primary:
        return result("NOT PASS", "unexpected primary reviewer")
    if first.get("status") in ("QUOTA", "UNAVAILABLE"):
        if not isinstance(first.get("reason"), str) or not first["reason"].strip():
            return result("NOT PASS", "fallback reason is missing")
        if len(attempts) == 1:
            return result("BLOCKED", "independent fallback has not reported")
        chosen, reviewer = attempts[1], fallback
    else:
        if len(attempts) != 1:
            return result("NOT PASS", "fallback allowed only for quota or unavailability")
        chosen, reviewer = first, primary
    if chosen.get("reviewer") != reviewer:
        return result("NOT PASS", "unexpected reviewer")
    if chosen.get("status") == "FAIL":
        return result("NOT PASS", "independent reviewer reported failure", reviewer)
    if chosen.get("status") != "PASS":
        return result("NOT PASS", "invalid reviewer status", reviewer)

    command = chosen.get("command")
    count, failures = chosen.get("tests"), chosen.get("failures")
    if not isinstance(command, str) or not command.strip():
        return result("NOT PASS", "test command missing", reviewer)
    if type(count) is not int or count < 1 or type(failures) is not int or failures != 0:
        return result("NOT PASS", "invalid or failing test counts", reviewer)
    try:
        if not Path(artifact).is_file() or not Path(log).is_file():
            return result("BLOCKED", "artifact or test log missing", reviewer)
        if Path(artifact).samefile(log):
            return result("NOT PASS", "artifact and log must be distinct", reviewer)
        artifact_sha, log_sha = _digest(artifact), _digest(log)
    except (OSError, ValueError):
        return result("BLOCKED", "artifact or test log unreadable or empty", reviewer)
    if (chosen.get("artifact_sha256"), chosen.get("log_sha256")) != (artifact_sha, log_sha):
        return result("NOT PASS", "artifact or test log does not match review", reviewer)

    final = packet.get("audit")
    if not isinstance(final, dict):
        return result("BLOCKED", "missing independent final audit", reviewer)
    if (final.get("auditor"), final.get("reviewer"), final.get("artifact_sha256"),
        final.get("log_sha256")) != (auditor, reviewer, artifact_sha, log_sha):
        return result("NOT PASS", "final audit does not match this review and artifact", reviewer)
    decision = gate(final, packet.get("rounds"))
    if decision in ("PASS", "PASS WITH NOTES"):
        out = result(decision, "CORE gate and bound review evidence accepted", reviewer)
        out["score"] = sum(final["scores"])
        return out
    return result(decision, "CORE acceptance conditions not met", reviewer)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "artifact", "log", "author", "primary", "fallback", "auditor"):
        parser.add_argument("--" + name, required=True)
    args = vars(parser.parse_args(argv))
    source = args.pop("packet")
    try:
        packet = json.loads(Path(source).read_text(encoding="utf-8"))
    except OSError:
        out = {"decision": "BLOCKED", "reason": "review packet unavailable"}
    except (ValueError, RecursionError):
        out = {"decision": "NOT PASS", "reason": "invalid JSON review packet"}
    else:
        out = assess(packet, **args)
    print(json.dumps(out, ensure_ascii=False))
    return {"PASS": 0, "PASS WITH NOTES": 0, "NOT PASS": 1, "BLOCKED": 2}[out["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
