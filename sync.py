import json, os, re, subprocess, tempfile, base64
from guard import check

FORK = "leez233/siyuan"
UP = "siyuan-note/siyuan"
ANDROID = "siyuan-note/siyuan-android"
URL = "https://github.com/" + UP + ".git"
FLOOR = (3, 9, 1, 0, 9)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def git(*args):
    return run("git", *args)


def api(repo, path):
    return json.loads(run("gh", "api", "repos/" + repo + "/" + path))


def emit(**kw):
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        for k, v in kw.items():
            if "\n" in v:
                raise ValueError(k)
            print(k + "=" + v, file=f)
            print(k, v)


def version(tag):
    m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:-(beta|rc)\.(\d+))?", tag)
    if m:
        a, b, c, stage, n = m.groups()
        return int(a), int(b), int(c), {"beta": 0, "rc": 1, None: 2}[stage], int(n or 0)


def android_ref(v):
    for c in api(ANDROID, "commits?path=build.gradle&per_page=30"):
        sha = c["sha"]
        raw = base64.b64decode(
            api(ANDROID, "contents/build.gradle?ref=" + sha)["content"]
        ).decode()
        if re.search(r'(?m)^\s*siyuanVersionName\s*=\s*"' + re.escape(v) + '"', raw):
            return sha
    raise ValueError("No matching Android source " + v)


def prepare(sha):
    git("fetch", "--no-tags", "--depth=1", URL, sha)
    check(sha)
    with tempfile.TemporaryDirectory() as d:
        os.environ["GIT_INDEX_FILE"] = d + "/idx"
        try:
            git("read-tree", sha)
            files = git("ls-files", ".github/workflows").splitlines()
            if files:
                git("update-index", "--force-remove", "--", *files)
            git("apply", "--cached", "--whitespace=nowarn", "s3-ua.patch")
            return git("write-tree")
        finally:
            del os.environ["GIT_INDEX_FILE"]


def push(branch, sha, tree, old=None):
    parents = ["-p", sha]
    if old:
        git("fetch", "--depth=1", "--no-tags", "origin", "refs/heads/" + branch)
        if git("rev-parse", "FETCH_HEAD") != old:
            raise ValueError("Branch changed")
        parents += ["-p", old]
    commit = git("commit-tree", tree, *parents, "-m", "S3 User-Agent on " + sha)
    git("push", "origin", commit + ":refs/heads/" + branch)
    return commit


def pending_tags(tags, released, official, started):
    # 已被后续正式发布取代的未发布标签不能阻塞队列。
    newest = max((version(t) for t in official if version(t)), default=FLOOR)
    result = []
    for t in tags:
        name = t["name"]
        number = version(name)
        if not number or number < FLOOR or name + "-ua" in released:
            continue
        if name not in official and (number < newest or name in started):
            continue
        result.append((number, name, t["commit"]["sha"]))
    return sorted(result)


def refs():
    items = json.loads(
        run(
            "gh",
            "api",
            "--paginate",
            "--slurp",
            "repos/" + FORK + "/branches?per_page=100",
        )
    )
    return {r["name"]: r["commit"]["sha"] for page in items for r in page}


def main():
    if (
        os.environ["GITHUB_REPOSITORY"] != FORK
        or git("remote", "get-url", "--push", "origin").removesuffix(".git")
        != "https://github.com/" + FORK
    ):
        raise ValueError("Unexpected push target")
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    heads = refs()
    dev = api(UP, "commits/dev")["sha"]
    old = heads.get("custom")
    oldtree = None
    previous = {"message": ""}
    if old:
        previous = api(FORK, "commits/" + old)["commit"]
        oldtree = previous["tree"]["sha"]
        if not re.fullmatch("S3 User-Agent on [0-9a-f]{40}", previous["message"]):
            raise ValueError("Custom contains manual edits")
        if previous["message"] == "S3 User-Agent on " + dev and not os.getenv(
            "RECHECK"
        ):
            dev = None
    tags = api(UP, "tags?per_page=100")
    released = {
        r["tag_name"] for r in api(FORK, "releases?per_page=100") if not r["draft"]
    }
    official = {
        r["tag_name"] for r in api(UP, "releases?per_page=100") if not r["draft"]
    }
    started = {b[6:] for b in heads if b.startswith("build/")}
    pending = pending_tags(tags, released, official, started)
    if dev:
        tree = prepare(dev)
    if pending:
        _, tag, sha = pending[0]
        reltree = prepare(sha)
        pkg = json.loads(git("show", sha + ":app/package.json"))
        v = tag[1:]
        if pkg["version"] != v or not re.fullmatch(
            r"pnpm@[0-9.]+", pkg["packageManager"]
        ):
            raise ValueError("Unexpected package metadata")

    if dev and (tree != oldtree or previous["message"] != "S3 User-Agent on " + dev):
        push("custom", dev, tree, old)
    if pending:
        android = android_ref(v)
        branch = "build/" + tag
        prior = heads.get(branch)
        if prior and api(FORK, "commits/" + prior)["commit"]["tree"]["sha"] == reltree:
            commit = prior
        else:
            commit = push(branch, sha, reltree, prior)
        emit(
            version=v,
            source=commit,
            upstream=sha,
            android_ref=android,
            packageManager=pkg["packageManager"],
        )


if __name__ == "__main__":
    main()
