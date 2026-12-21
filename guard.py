import hashlib, json, re, subprocess


def snapshot(ref):
    def read(path):
        return subprocess.check_output(["git", "show", ref + ":" + path], text=True)

    result = {}

    def protect(path, patterns):
        text = read(path)
        for name, pattern in patterns.items():
            parts = re.findall(pattern, text, re.M | re.S)
            if not parts:
                raise ValueError(path + " missing " + name)
            result[path + " " + name] = hashlib.sha256(
                "\n".join(parts).encode()
            ).hexdigest()

    for path, name in [
        ("conf/sync", "S3"),
        ("apicontract/sync", "SyncS3"),
        ("apicontract/system_conf", "SystemS3"),
    ]:
        protect(
            "kernel/" + path + ".go", {name: r"^type " + name + r" struct \{.*?^\}"}
        )
    protect(
        "kernel/model/repository.go",
        {"S3": r"^\s*case conf.ProviderS3:.*?(?=^\s*case conf.ProviderWebDAV:)"},
    )
    for path, names in [
        ("sync", ["validateSyncS3", "SetSyncProviderS3"]),
        ("sync_probe", ["newS3ProbeClient", "TestSyncProviderS3"]),
        ("api/sync", ["setSyncProviderS3Contract"]),
    ]:
        protect(
            "kernel/" + ("model/" if "/" not in path else "") + path + ".go",
            {n: r"^func " + n + r"\(.*?^\}" for n in names},
        )
    protect(
        "app/src/config/tabs/syncUi.ts", {"form": r'configKey: "s3".*?^        \],'}
    )
    modules = read("kernel/go.mod")
    for repo, pattern in (
        ("dejavu", r"cloud/(?:s3[^/]*|cloud)\.go"),
        ("httpclient", r"[^/]+\.go"),
    ):
        # 仅比较请求链路源码，快照恢复等无关更新不需要人工审核。
        spec = r"github\.com/siyuan-note/" + repo
        pins = re.findall(
            r"(?m)^\s*" + spec + r" v[0-9.]+-\d+-([0-9a-f]{12})\s*$", modules
        )
        if len(pins) != 1 or re.search(r"(?m)^[^/\n]*" + spec + r"[^\n]*=>", modules):
            raise ValueError("Review dependency reference: " + repo)
        contents = json.loads(
            subprocess.check_output(
                [
                    "gh",
                    "api",
                    f"repos/siyuan-note/{repo}/git/trees/{pins[0]}?recursive=1",
                ],
                text=True,
            )
        )
        if contents.get("truncated"):
            raise ValueError("Incomplete dependency tree: " + repo)
        for file in contents["tree"]:
            path = file["path"]
            if re.fullmatch(pattern, path) and not path.endswith("_test.go"):
                result[repo + "/" + path] = file["sha"]
    for name in ["path", "working", "working_mobile"]:
        protect(
            "kernel/util/" + name + ".go",
            {"UA": r"^[^\n]*(?:UserAgent\s*=|httpclient\.SetUserAgent\()[^\n]*"},
        )
    return result


def check(ref):
    with open("guard.json") as source:
        expected = json.load(source)
    actual = snapshot(ref)
    changed = [
        k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k)
    ]
    if changed:
        raise ValueError("S3 UA review required: " + ", ".join(changed))
