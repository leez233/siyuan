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
    protect(
        "kernel/go.mod",
        {
            "transport": r"^\s*(?:replace )?github.com/(?:siyuan-note/(?:dejavu|httpclient)|aws/aws-sdk-go-v2(?:/service/s3)?|aws/smithy-go) [^\n]+"
        },
    )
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
