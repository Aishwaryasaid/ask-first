"""Tests for the safety checks. Run with: python3 -m unittest"""
import unittest

from approve import check, plan


def state(previous=True, **facts):
    now = {"image": "nginx:1.27", "command": None, "memory": "50Mi",
           "waiting": None, "exit_reason": None, "exit_code": None, "restarts": 0, **facts}
    before = (3, {"nginx": {"image": "nginx:1.27", "command": None, "memory": None}})
    return {"pod": "shop-1", "healthy": False, "containers": {"nginx": now},
            "previous": before if previous else None}


def answer(action, **values):
    return {"action": action, "container": "nginx", "new_image": "", "new_memory": "", **values}


BAD_IMAGE = {"image": "nginx:1.27-oops", "waiting": "ImagePullBackOff"}
OOM = {"waiting": "CrashLoopBackOff", "exit_reason": "OOMKilled", "exit_code": 137}
CRASH = {"waiting": "CrashLoopBackOff", "exit_reason": "Error", "exit_code": 1}


class Checks(unittest.TestCase):
    def allowed(self, a, s):
        self.assertIsNone(check(a, s))

    def blocked(self, a, s):
        self.assertIsNotNone(check(a, s))

    def test_image(self):
        self.allowed(answer("set_image", new_image="nginx:1.27"), state(**BAD_IMAGE))
        for bad in ("", "nginx", "nginx:latest", "nginx:1.27-oops", "evil:1.27"):
            self.blocked(answer("set_image", new_image=bad), state(**BAD_IMAGE))
        self.blocked(answer("set_image", new_image="nginx:1.26"), state(**CRASH))

    def test_memory(self):
        self.allowed(answer("set_memory", new_memory="256Mi"), state(**OOM))
        self.blocked(answer("set_memory", new_memory=""), state(**OOM))
        self.blocked(answer("set_memory", new_memory="256Mi"), state(**{**OOM, "memory": "1Gi"}))
        self.blocked(answer("set_memory", new_memory="256Mi"), state(**{**OOM, "memory": None}))
        self.blocked(answer("set_memory", new_memory="256Mi"), state(**CRASH))

    def test_rollback(self):
        self.allowed(answer("rollback"), state(**CRASH))
        self.blocked(answer("rollback"), state(**OOM))
        self.blocked(answer("rollback"), state(**BAD_IMAGE))
        self.blocked(answer("rollback"), state(previous=False, **CRASH))

    def test_none_and_unknown_container(self):
        self.blocked(answer("none"), state(**CRASH))
        self.blocked(answer("rollback", container="other"), state(**CRASH))

    def test_rollback_goes_to_the_version_the_human_saw(self):
        self.assertIn("--to-revision=3", plan(answer("rollback"), state(**CRASH))[1])


if __name__ == "__main__":
    unittest.main()
