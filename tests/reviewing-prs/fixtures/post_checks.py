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


ASSEMBLE = HERE.parents[2] / "skills/reviewing-prs/scripts/assemble-round.py"
BUILD = HERE.parents[2] / "skills/reviewing-prs/scripts/build-review-page.py"
COLLECTED_KEYS = ("repo", "number", "url", "title", "head", "owner", "bucket", "status", "checks", "conflict", "size")


def check_post_standing():
    """An earlier verdict that stands never reaches GitHub: only lines the operator pressed and confirmed do."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        world = root / "world.json"
        env = {**os.environ, "PATH": str(HERE / "post-stub") + os.pathsep + os.environ["PATH"],
               "POST_WORLD": str(world), "PYTHONDONTWRITEBYTECODE": "1", "XDG_STATE_HOME": str(root / "state")}
        def put(file, value):
            (root / file).write_text(json.dumps(value))
        def get(file):
            return json.loads((root / file).read_text())
        def script(path, *args):
            return subprocess.run([sys.executable, str(path), *map(str, args)], env=env, capture_output=True, text=True)
        def run(*args, want=0):
            result = script(POST, args[0], root, *args[1:])
            assert result.returncode == want, (args[0], result.stdout, result.stderr)
            return result.stdout + result.stderr
        def prepare(*entries, want=0):
            lines = root / "lines.txt"
            lines.write_text("".join(entry + "\n" for entry in entries))
            echo = run("prepare", lines, want=want)
            return echo, hashlib.sha256((root / "plan.json").read_bytes()).hexdigest()
        def comments_posted():
            return [c for c in get(world)["calls"] if c[0] == "POST" and c[1].endswith("/comments")]
        def assemble(*extra):
            result = script(ASSEMBLE, root / "collected.json", root / "blocks", root / "round.json", *extra)
            assert result.returncode == 0, result.stderr
            return {ref_of(card): card for card in get("round.json")["prs"]}
        def ref_of(card):
            return f"{card['repo']}#{card['number']}"

        # Card 1 carries an earlier request for changes at its head that its reader says still stands; card 2 has none.
        sample = json.loads((HERE / "sample-round.json").read_text())["prs"][0]
        notes = "Keep the old rounding."
        posted_body = f'Verdict: request changes\nHead: {HEAD}\nNotes: "{notes}"'
        prior = {"verdict": "request changes", "head": HEAD, "notes": notes, "postedAt": "2026-12-03T17:20:00Z", "superseded": False}
        collected, remote, index = [], {}, {}
        (root / "blocks").mkdir()
        for i, ref in enumerate([REF, REF2], 1):
            pr = {key: sample[key] for key in COLLECTED_KEYS}
            pr.update(repo="acme/shop", number=i, url=f"https://github.com/acme/shop/pull/{i}", head=HEAD)
            block = {key: value for key, value in sample.items() if key not in COLLECTED_KEYS and key != "readerFailed"}
            block.update(ref=ref, head=HEAD)
            if i == 1:
                pr["priorVerdict"] = prior
                block["priorFeedback"] = {"stands": True, "why": "Nothing changed since your verdict."}
            collected.append(pr)
            (root / "blocks" / f"{i}.json").write_text(json.dumps(block))
            index[ref] = {"input": f"input-{i}.json", "read": "card"}
            put(f"input-{i}.json", {"ref": ref, "baseBranch": "main", "author": "octo", "owner": "No owner",
                                    "ownership": {"kind": "none", "role": None}, "head": HEAD,
                                    "repo": {"name": "acme/shop", "visibility": "PUBLIC", "defaultBranch": "main"}})
            remote[str(i)] = {"state": "open", "draft": False, "title": "Fix totals", "body": "Body",
                              "user": {"login": "octo", "type": "User"},
                              "base": {"ref": "main", "repo": {"full_name": "acme/shop", "visibility": "public"}},
                              "head": {"sha": HEAD, "repo": {"full_name": "acme/shop"}}, "requested_reviewers": [],
                              "requested_teams": [], "comments": []}
        remote["1"]["comments"] = [{"user": {"login": "octo"}, "body": posted_body, "created_at": "2026-12-03T17:20:00Z"}]
        put("collected.json", {"scope": "2 open pull requests", "generated": "Collected 2026-12-04 22:40 PST",
                               "notices": [], "prs": collected, "merged": []})
        put("reader-inputs.json", {"operator": "octo", "prs": index})
        put("heads.json", {REF: HEAD, REF2: HEAD})
        put(world, {"login": "octo", "prs": remote, "calls": []})
        cards = assemble()
        assert cards[REF]["priorVerdict"]["stands"] is True and "priorVerdict" not in cards[REF2], cards

        # The operator presses the same verdict again on card 1 and Merge on card 2: only card 2's comment posts.
        echo, digest = prepare(f"{REF} @ {HEAD} | request changes | {notes}", f"{REF2} @ {HEAD} | merge | ")
        first, second = echo.split(f"{REF2}  ")
        assert "Identical verdict already posted. Skip the comment." in first and "Post this comment." in second, echo
        run("apply", digest)
        assert [c[1] for c in comments_posted()] == ["repos/acme/shop/issues/2/comments"], comments_posted()

        # Rebuilt from the results, every card stands, so no decision is left.
        cards = assemble("--results", root / "results.json")
        assert all(card["priorVerdict"]["stands"] for card in cards.values()), cards
        built = script(BUILD, root / "round.json", root / "review.html", "--heads", root / "heads.json")
        assert built.returncode == 0, built.stderr

        # With every card standing and nothing pressed, there is nothing to prepare and nothing is written.
        writes = len([c for c in get(world)["calls"] if c[0] != "GET"])
        assert "Prepared 0" in prepare(want=1)[0]
        assert len([c for c in get(world)["calls"] if c[0] != "GET"]) == writes, "an empty batch must write nothing"

        # A standing card the operator presses again with new notes is prepared and posted like any other.
        echo, digest = prepare(f"{REF} @ {HEAD} | request changes | Also keep the cap.")
        assert "Add a second comment" in echo, echo
        run("apply", digest)
        assert [c[1] for c in comments_posted()][-1] == "repos/acme/shop/issues/1/comments" and len(comments_posted()) == 2


def check_post_after_hold():
    """An identical verdict a later hold superseded is no longer in effect, so a fresh confirmation posts it again."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        world = root / "world.json"
        env = {**os.environ, "PATH": str(HERE / "post-stub") + os.pathsep + os.environ["PATH"],
               "POST_WORLD": str(world), "PYTHONDONTWRITEBYTECODE": "1", "XDG_STATE_HOME": str(root / "state")}
        def put(file, value):
            (root / file).write_text(json.dumps(value))
        def get(file):
            return json.loads((root / file).read_text())
        def script(path, *args):
            return subprocess.run([sys.executable, str(path), *map(str, args)], env=env, capture_output=True, text=True)
        def run(*args, want=0):
            result = script(POST, args[0], root, *args[1:])
            assert result.returncode == want, (args[0], result.stdout, result.stderr)
            return result.stdout + result.stderr
        def prepare(*entries):
            lines = root / "lines.txt"
            lines.write_text("".join(entry + "\n" for entry in entries))
            echo = run("prepare", lines)
            return echo, hashlib.sha256((root / "plan.json").read_bytes()).hexdigest()
        def update(number, **fields):
            state = get(world)
            state["prs"][str(number)].update(fields)
            put(world, state)
        def posts(number):
            return [c for c in get(world)["calls"] if c[0] == "POST" and c[1] == f"repos/acme/shop/issues/{number}/comments"]
        def outcome(ref):
            return [r for r in get("results.json")["results"] if r["ref"] == ref][-1]
        def ref_of(card):
            return f"{card['repo']}#{card['number']}"

        notes = "Keep the old rounding."
        verdict = {"user": {"login": "octo"}, "created_at": "2026-12-03T17:20:00Z",
                   "body": f'Verdict: request changes\nHead: {HEAD}\nNotes: "{notes}"'}
        hold = {"user": {"login": "octo"}, "created_at": "2026-12-04T09:00:00Z",
                "body": f"Fleet: hold\nHead: {HEAD[:7]}\nScores: V=3 U=2\nDetail: The base branch changed after the verdict."}
        refs = [f"acme/shop#{i}" for i in (1, 2, 3)]
        sample = json.loads((HERE / "sample-round.json").read_text())["prs"][0]
        collected, remote, index = [], {}, {}
        (root / "blocks").mkdir()
        for i, ref in enumerate(refs, 1):
            pr = {key: sample[key] for key in COLLECTED_KEYS}
            pr.update(repo="acme/shop", number=i, url=f"https://github.com/acme/shop/pull/{i}", head=HEAD,
                      priorVerdict={"verdict": "request changes", "head": HEAD, "notes": notes,
                                    "postedAt": verdict["created_at"], "superseded": i != 3})
            block = {key: value for key, value in sample.items() if key not in COLLECTED_KEYS and key != "readerFailed"}
            block.update(ref=ref, head=HEAD, priorFeedback={"stands": True, "why": "Nothing changed since your verdict."})
            collected.append(pr)
            (root / "blocks" / f"{i}.json").write_text(json.dumps(block))
            index[ref] = {"input": f"input-{i}.json", "read": "card"}
            put(f"input-{i}.json", {"ref": ref, "baseBranch": "main", "author": "octo", "owner": "No owner",
                                    "ownership": {"kind": "none", "role": None}, "head": HEAD,
                                    "repo": {"name": "acme/shop", "visibility": "PUBLIC", "defaultBranch": "main"}})
            # Pull requests 1 and 2 carry the verdict and then a hold; pull request 3 carries the verdict alone.
            remote[str(i)] = {"state": "open", "draft": False, "title": "Fix totals", "body": "Body",
                              "user": {"login": "octo", "type": "User"},
                              "base": {"ref": "main", "repo": {"full_name": "acme/shop", "visibility": "public"}},
                              "head": {"sha": HEAD, "repo": {"full_name": "acme/shop"}}, "requested_reviewers": [],
                              "requested_teams": [], "comments": [verdict, hold] if i != 3 else [verdict]}
        put("collected.json", {"scope": "3 open pull requests", "generated": "Collected 2026-12-04 22:40 PST",
                               "notices": [], "prs": collected, "merged": []})
        put("reader-inputs.json", {"operator": "octo", "prs": index})
        put("heads.json", {ref: HEAD for ref in refs})
        put(world, {"login": "octo", "prs": remote, "calls": []})
        same = lambda ref: f"{ref} @ {HEAD} | request changes | {notes}"
        result = script(ASSEMBLE, root / "collected.json", root / "blocks", root / "round.json")
        assert result.returncode == 0, result.stderr

        # Prepare: the superseded verdict is posted again, while the one still in effect is skipped.
        echo, digest = prepare(same(refs[0]), same(refs[2]))
        superseded, effective = echo.split(f"{refs[2]}  ")
        assert "Identical verdict already posted" not in superseded and "later hold" in superseded, echo
        assert "Identical verdict already posted. Skip the comment." in effective, echo

        # Apply: one comment, recorded as posted by this confirmation, and nothing on the verdict still in effect.
        run("apply", digest)
        assert len(posts(1)) == 1 and not posts(3), get(world)["calls"]
        first, skipped = outcome(refs[0]), outcome(refs[2])
        assert first["comment"] == "posted" and first["posted"] and first.get("confirmedAt"), first
        assert skipped["comment"] == "already posted" and skipped.get("confirmedAt"), skipped

        # Retry: applying the same confirmation again writes nothing and still credits the comment to it.
        run("apply", digest)
        assert len(posts(1)) == 1 and outcome(refs[0])["comment"] == "posted", get("results.json")

        # A lost reply on the fresh post: the retry finds the comment and records that this confirmation posted it.
        update(2, commentErrorAfterSend="timeout while waiting for server")
        _, digest = prepare(same(refs[1]))
        run("apply", digest, want=2)
        assert outcome(refs[1])["comment"] == "unknown" and len(posts(2)) == 1
        run("apply", digest)
        assert len(posts(2)) == 1 and outcome(refs[1])["comment"] == "posted", outcome(refs[1])

        # A hold posted after preparing a skip leaves the verdict out of effect: apply refuses instead of skipping.
        _, digest = prepare(same(refs[2]))
        state = get(world)
        state["prs"]["3"]["comments"].append({**hold, "created_at": "2026-12-05T12:00:00Z"})
        put(world, state)
        assert "Prepare and confirm a new echo" in run("apply", digest, want=1) and not posts(3)

        # Recollection after the fresh post reads the new verdict, after the hold, as the one in effect.
        sys.path.insert(0, str(POST.parent))
        try:
            from receipts import prior_verdict
        finally:
            sys.path.pop(0)
        comments = [{"author": c["user"], "createdAt": c["created_at"], "body": c["body"]} for c in get(world)["prs"]["1"]["comments"]]
        prior = prior_verdict(comments, "octo")
        assert prior.superseded is False and prior.verdict.at == "2026-12-05T11:00:00Z", prior

        # Reassembly from the results stands the reposted cards, keeps pull request 3's collected state, and carries
        # when each confirmation finished so the page can tell an acknowledged choice from a later one.
        result = script(ASSEMBLE, root / "collected.json", root / "blocks", root / "round.json", "--results", root / "results.json")
        assert result.returncode == 0, result.stderr
        cards = {ref_of(card): card for card in get("round.json")["prs"]}
        for ref in refs[:2]:
            assert cards[ref]["priorVerdict"]["stands"] is True and cards[ref]["priorVerdict"].get("confirmedAt"), cards[ref]
        assert cards[refs[2]]["priorVerdict"]["stands"] is True and cards[refs[2]]["priorVerdict"].get("confirmedAt") \
            and cards[refs[2]]["priorVerdict"]["postedAt"] == verdict["created_at"], cards[refs[2]]


if __name__ == "__main__":
    check_post()
    check_post_standing()
    check_post_after_hold()
