import os
import unittest
from unittest.mock import patch

import guard
import sync


class Policy(unittest.TestCase):
    def test_channels(self):
        for bad in [
            "v3.9.1-alpha.1",
            "v3.9.1-dev",
            "v3.9.1-beta.9-ua",
            "dev",
            "v1.2.3;echo",
        ]:
            self.assertIsNone(sync.version(bad))
        tags = [
            "v3.9.1-beta.9",
            "v3.9.1-beta.10",
            "v3.9.1-rc.1",
            "v3.9.1",
            "v3.9.2-beta.1",
        ]
        self.assertEqual(sorted(tags[::-1], key=sync.version), tags)

    def test_queue(self):
        names = [
            "v3.9.1-alpha.1",
            "v3.9.1-beta.8",
            "v3.9.1-beta.9",
            "v3.9.1-beta.10",
            "v3.9.1-rc.1",
            "v3.9.1",
        ]
        tags = [dict(name=n, commit=dict(sha="test")) for n in names[::-1]]
        queue = sync.pending_tags(tags, {"v3.9.1-beta.9-ua"}, set(names[2:5]), set())
        self.assertEqual([q[1] for q in queue], names[3:])
        queue = sync.pending_tags(tags, set(), {names[4]}, {names[5]})
        self.assertEqual([q[1] for q in queue], [names[4]])

    def test_destination(self):
        with patch.dict(os.environ, GITHUB_REPOSITORY=sync.UP):
            with self.assertRaisesRegex(ValueError, "Unexpected push target"):
                sync.main()
        with patch.dict(os.environ, GITHUB_REPOSITORY=sync.FORK), patch(
            "sync.git", return_value=sync.URL
        ):
            with self.assertRaisesRegex(ValueError, "Unexpected push target"):
                sync.main()


@unittest.skipUnless(
    os.getenv("BASE_REF"), "Set BASE_REF to the reviewed upstream commit"
)
class Protection(unittest.TestCase):
    def test_changed_transport(self):
        ref = os.environ["BASE_REF"]
        guard.check(ref)
        original = guard.subprocess.check_output

        def read(args, **kwargs):
            s = original(args, **kwargs)
            if args[-1].endswith("model/repository.go"):
                return s.replace(
                    "httpclient.NewUserAgentClient", "httpclient.NewClient"
                )
            return s

        with patch("guard.subprocess.check_output", side_effect=read):
            with self.assertRaisesRegex(ValueError, "repository.go"):
                guard.check(ref)

    def test_unrelated_change(self):
        original = guard.subprocess.check_output

        def read(args, **kwargs):
            if args[0] != "git":
                return original(args, **kwargs)
            return original(args, **kwargs) + "\n// unrelated change\n"

        with patch("guard.subprocess.check_output", side_effect=read):
            guard.check(os.environ["BASE_REF"])

    def test_dependency_transport_change(self):
        import json

        original = guard.subprocess.check_output

        def read(args, **kwargs):
            raw = original(args, **kwargs)
            if args[0] == "gh":
                payload = json.loads(raw)
                for f in payload["tree"]:
                    if f["path"] == "cloud/s3.go":
                        f["sha"] = "0" * 40
                return json.dumps(payload)
            return raw

        with patch("guard.subprocess.check_output", side_effect=read):
            with self.assertRaisesRegex(ValueError, "dejavu/cloud/s3.go"):
                guard.check(os.environ["BASE_REF"])
