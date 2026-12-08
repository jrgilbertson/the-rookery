"""Exercise both posting commands against a stateful gh, even across a partial failure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
POST = HERE.parents[2] / "skills/reviewing-prs/scripts/post-verdicts.py"
HEAD = "a" * 40
REF = "acme/shop#1"
REF2 = "acme/shop#2"
NOTE = "Literal $(false) `false` and \"quotes\" | more"


def check_post():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        world = root / "world.json"
        env = {**os.environ, "PATH": str(HERE / "post-stub") + os.pathsep + os.environ["PATH"],
               "POST_WORLD": str(world), "PYTHONDONTWRITEBYTECODE": "1"}
        def put(file, value):
            (root / file).write_text(json.dumps(value))
        def get(file):
            return json.loads((root / file).read_text())
        def run(*args, want=0):
            result = subprocess.run([sys.executable, str(POST), args[0], str(root), *args[1:]],
                                    env=env, capture_output=True, text=True)
            assert result.returncode == want, (args[0], result.stdout, result.stderr)
            return result.stdout + result.stderr
        def prepare(*entries):
            lines = root / "lines.txt"
            lines.write_text("\n".join(entries) + "\n")
            echo = run("prepare", str(lines))
            digest = hashlib.sha256((root / "plan.json").read_bytes()).hexdigest()
            assert digest in echo
            return echo, digest
        def update(number, **fields):
            state = get(world)
            state["prs"][str(number)].update(fields)
            put(world, state)
        def writes():
            return [c for c in get(world)["calls"] if c[0] != "GET"]
        def line(ref, word, note=""):
            return f"{ref} @ {HEAD} | {word} | {note}"

        card = json.loads((HERE / "sample-round.json").read_text())["prs"][0]
        refs = [REF, REF2]
        cards, index, remote = [], {}, {}
        for i, ref in enumerate(refs, 1):
            cards.append({**card, "repo":"acme/shop","number":i,"head":HEAD})
            index[ref] = {"input":f"input-{i}.json","read":"card"}
            put(f"input-{i}.json", {"ref":ref, "baseBranch":"main","author":"octo","owner":"No owner",
                                    "ownership":{"kind":"none","role":None}, "head":HEAD,
                                    "repo":{"name":"acme/shop","visibility":"PUBLIC","defaultBranch":"main"}})
            remote[str(i)] = {"state":"open", "draft":False, "title":"Fix totals","body":"Body",
                              "user":{"login":"octo","type":"User"}, "base":{"ref":"main","repo":{"full_name":"acme/shop","visibility":"public"}},
                              "head":{"sha":HEAD,"repo":{"full_name":"acme/shop"}}, "requested_reviewers":[{"login":"octo"}],
                              "requested_teams":[{"slug":"core"}], "comments":[]}
        put("reader-inputs.json", {"operator":"octo","prs":index})
        put("round.json", {"prs":cards})
        put("heads.json",{ref:HEAD for ref in refs})
        put(world, {"login":"octo","prs":remote,"calls":[]})
        put("round.json", {"prs": [cards[0], {}]})
        (root / "lines.txt").write_text(line(REF, "merge"))
        assert "missing" in run("prepare", str(root / "lines.txt"), want=1)
        put("round.json", {"prs": cards})
        good = line(REF, "request changes", NOTE)
        echo, digest = prepare(good, line(REF2,"approve"), line(REF2,"merge").replace(HEAD,"b"*40), good)
        assert echo.count("Rejected") >= 1 and all(term in echo.lower() for term in ("duplicate","head","unknown"))
        assert not writes()
        run("apply", "0"*64, want=1)
        body_path = next(root.rglob("*.body"))
        orig = body_path.read_bytes()
        body_path.write_text("Tampered")
        run("apply", digest, want=1)
        assert not writes()
        body_path.write_bytes(orig)
        update(1, reviewError="HTTP 422 review refused")
        run("apply", digest, want=2)
        first = get("results.json")["results"][0]
        assert first["posted"] and first["review"] == "refused"
        assert writes()[0][2]["body"].encode() == orig
        assert NOTE.replace('"', "'") in orig.decode()
        update(1, reviewError=None)
        run("apply", digest)
        assert [w[1].split("/")[-1] for w in writes()] == ["comments","reviews","reviews"]
        assert writes()[-1][2]["body"].encode() == orig
        echo, digest = prepare(line(REF,"merge","changed"),line(REF2,"merge"))
        assert "replace" in echo.lower()
        update(1,state="closed")
        update(2,head={"sha":"b"*40,"repo":{"full_name":"acme/shop"}})
        run("apply",digest,want=2)
        assert writes()[-1][1].endswith("issues/2/comments") and HEAD in writes()[-1][2]["body"]
        moved = get("results.json")["results"][-1]
        assert "moved" in moved["difference"].lower() and "open" in moved["request"].lower()
        update(2,head={"sha":HEAD,"repo":{"full_name":"acme/shop"}})
        echo, digest = prepare(line(REF2,"defer").rstrip())
        count = len(writes())
        assert "retract" in echo.lower()
        run("apply",digest)
        assert len(writes()) == count
        echo, digest = prepare(line(REF2,"merge","another note"))
        assert "second" in echo.lower()
        update(2,commentErrorAfterSend="timeout while waiting for server")
        run("apply",digest,want=2)
        assert "unknown" in str(get("results.json")).lower()
        run("apply",digest)
        assert [c[1].split("/")[-1] for c in writes()[count:]] == ["comments","reviews"]
        update(2,requested_reviewers=[{"login":"octo"}])
        echo, digest = prepare(line(REF2,"not applicable"))
        assert "team" in echo.lower() and "retract the posted Merge" in echo
        run("apply",digest)
        assert writes()[-1][0] == "DELETE"
        count = len(writes())
        update(2,requested_reviewers=[{"login":"octo"}])
        run("apply",digest)
        assert len(writes()) == count, "Retry removed the newly requested reviewer"
        _, fresh = prepare(line(REF2,"not applicable"))
        assert fresh != digest, "An identical new echo needs a distinct confirmation"
        run("apply",fresh)
        assert len(writes()) == count + 1
        echo, digest = prepare(line(REF2,"merge","fresh"))
        before = len(writes())
        update(2,body="Owner: runner · Author: worker · Operator: octo")
        run("apply",digest,want=1)
        update(2,body="",base={"ref":"release","repo":{"full_name":"acme/shop","visibility":"public"}})
        run("apply",digest,want=1)
        update(2,base={"ref":"main","repo":{"full_name":"acme/shop","visibility":"private"}})
        run("apply",digest,want=1)
        update(2,base={"ref":"main","repo":{"full_name":"acme/shop","visibility":"public"}})
        echo, digest = prepare(line(REF2,"merge","fresh"))
        update(2,requested_reviewers=[{"login":"octo"}])
        run("apply",digest)
        assert [w[1].split("/")[-1] for w in writes()[before:]] == ["comments"]
        assert "after preparation" in get("results.json")["results"][-1]["request"]
        # The first PR succeeded; only the second PR's review needs a retry.
        update(1,state="open",requested_reviewers=[{"login":"octo"}])
        update(2,reviewError="HTTP 422 review refused")
        _, digest = prepare(line(REF,"merge"),line(REF2,"merge"))
        run("apply",digest,want=2)
        update(1,requested_reviewers=[{"login":"octo"}])
        update(2,reviewError=None)
        before = len(writes())
        run("apply",digest)
        assert [w[1] for w in writes()[before:]] == ["repos/acme/shop/pulls/2/reviews"]

        # If a lost reply leaves a request outstanding, it might be a new one.
        update(1,reviewErrorAfterSend="timeout")
        _, digest = prepare(line(REF,"merge"))
        run("apply",digest,want=2)
        update(1,requested_reviewers=[{"login":"octo"}])
        before = len(writes())
        text = run("apply",digest,want=1)
        assert "new echo" in text and len(writes()) == before
        update(1,requested_reviewers=[])
        run("apply",digest)
        update(1,requested_reviewers=[{"login":"octo"}])
        run("apply",digest)
        assert len(writes()) == before
        # Removing a confirmed comment does not authorize the old plan to recreate it.
        update(1,comments=[])
        run("apply",digest,want=1)
        assert len(writes()) == before
        change = get(world)
        change["authError"] = "HTTP 401"
        put(world,change)
        run("apply",digest,want=1)
        assert len(writes()) == before

        # Posting decides from the operator's newest verdict or hold, never from the newest verdict alone.
        change = get(world)
        change.pop("authError")
        put(world,change)
        def said(body, at):
            return {"user":{"login":"octo"},"body":body,"created_at":at,"html_url":"https://example.test/c"}
        def verdict(word, note="", at="2026-12-01T00:00:00Z"):
            return said(f'Verdict: {word}\nHead: {HEAD}\nNotes: "{note}"', at)
        def hold(at, detail="Look again."):
            return said(f"Fleet: hold\nHead: {HEAD[:7]}\nScores: V=2 U=1\nDetail: {detail}", at)
        first_hold = hold("2026-12-02T00:00:00Z")
        # A hold after the identical verdict: post it again.
        update(1,requested_reviewers=[],comments=[verdict("merge"), first_hold])
        echo, digest = prepare(line(REF,"merge"))
        assert "A hold came after the identical verdict. Post this comment again." in echo, echo
        before = len(writes())
        run("apply",digest)
        assert [w[1] for w in writes()[before:]] == ["repos/acme/shop/issues/1/comments"]
        # An identical verdict that still stands: skip it.
        update(1,comments=[verdict("merge")])
        echo, digest = prepare(line(REF,"merge"))
        assert "Skip the comment" in echo, echo
        before = len(writes())
        run("apply",digest)
        assert len(writes()) == before
        # Prepare skipped a standing verdict, then a hold landed: apply refuses.
        update(1,comments=[verdict("merge"), hold("2026-12-06T00:00:00Z")])
        text = run("apply",digest,want=1)
        assert "Prepare and confirm a new echo" in text and len(writes()) == before
        # Prepare saw hold H1; a second hold H2, newer than any post, lands before apply.
        update(1,comments=[verdict("request changes","No."), first_hold])
        echo, digest = prepare(line(REF,"merge"))
        assert "Replace the newest posted verdict" in echo, echo
        update(1,comments=[verdict("request changes","No."), first_hold, hold("2026-12-06T00:00:00Z", "Again.")])
        text = run("apply",digest,want=1)
        assert "Prepare and confirm a new echo" in text and len(writes()) == before
        # The same hold text at the same second, twice: the count still tells them apart.
        update(1,comments=[verdict("request changes","No."), first_hold])
        _, digest = prepare(line(REF,"merge"))
        update(1,comments=[verdict("request changes","No."), first_hold, first_hold])
        run("apply",digest,want=1)
        assert len(writes()) == before
        # A hold after a different verdict keeps the echo wording that compares with that verdict.
        update(1,comments=[verdict("merge","a"), first_hold])
        assert "second comment" in prepare(line(REF,"merge","b"))[0]
        assert "Replace the newest posted verdict" in prepare(line(REF,"request changes","x"))[0]
        assert "retract the posted Merge" in prepare(line(REF,"not applicable"))[0]


if __name__ == "__main__":
    check_post()
