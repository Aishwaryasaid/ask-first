"""Show the saved suggestion, ask a human, and only then let the fixer apply it. No AI in here."""
import json
import subprocess

from investigate import AGENT, APP, NAMESPACE, SUGGESTION_FILE, check, get_state

FIXER = "system:serviceaccount:agents:fixer"


def plan(answer, state):
    """Turn an allowed answer into (what the human reads, the exact kubectl command)."""
    name = answer["container"]
    now = state["containers"][name]
    target = f"deployment/{APP}"
    if answer["action"] == "set_image":
        return (f"image: {now['image']}  ->  {answer['new_image']}",
                ["set", "image", target, f"{name}={answer['new_image']}"])
    if answer["action"] == "set_memory":
        return (f"memory limit: {now['memory']}  ->  {answer['new_memory']}",
                ["set", "resources", target, "-c", name, f"--limits=memory={answer['new_memory']}"])
    revision, before = state["previous"]
    return (f"roll back to revision {revision}:\n  {json.dumps(before)}",
            ["rollout", "undo", target, f"--to-revision={revision}"])


def apply_fix(command):
    """The only place anything is changed, and it runs as the fixer."""
    cmd = ["kubectl", *command, "-n", NAMESPACE, f"--as={FIXER}"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"The fix failed: {result.stderr.strip()}")
    print(result.stdout.strip())


def main():
    if not SUGGESTION_FILE.exists():
        raise SystemExit("No suggestion yet. Run this first: python3 investigate.py")
    saved = json.loads(SUGGESTION_FILE.read_text())
    answer, state = saved["answer"], get_state()

    # The cluster may have changed since the investigation, so check again
    if saved["generation"] != state["generation"]:
        raise SystemExit(f"{APP} has changed since the investigation. Run investigate.py again.")
    problem = check(answer, state)
    if problem:
        raise SystemExit(f"Stopped: {problem}. Nothing was changed.")

    summary, command = plan(answer, state)
    print(f"What's wrong: {answer['cause']}")
    print(f"\nProposed change to {NAMESPACE}/{APP}:\n  {summary}")
    if input("\nType yes to approve: ").strip().lower() != "yes":
        raise SystemExit("Not approved. Nothing was changed.")

    apply_fix(command)
    SUGGESTION_FILE.unlink()
    print("Fix applied. Waiting up to 60s for the new pod (Ctrl+C is safe now)...", flush=True)
    subprocess.run(["kubectl", "rollout", "status", f"deployment/{APP}", "--timeout=60s",
                    "-n", NAMESPACE, f"--as={AGENT}"])


if __name__ == "__main__":
    main()
