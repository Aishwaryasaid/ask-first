# Ask First

An AI agent that investigates broken Kubernetes apps, but can't change anything until a human says yes.

```
broken app -> investigator collects evidence -> AI suggests one fix
           -> safety checks -> human types "yes" -> fixer applies it
```

## Why

An AI model can sound confident and still be wrong. While I was building this, the model
found the right cause, then left out the container name and suggested the `latest` tag.
So the safety here doesn't depend on the AI being right:

1. **Two identities.** `investigator` can only read. `fixer` can only update one deployment.
   Kubernetes RBAC enforces this, not the prompt.
2. **A short list of actions.** The AI picks from a list. It can't write its own commands.
3. **Checks against the cluster.** For example, it can't raise memory unless the container
   really was `OOMKilled`. A rejected answer goes back to the AI with the reason, up to 3 tries.
4. **A human decides.** You see the exact change before you approve it.

## What it can fix

| Problem | Status you see | Fix | Main limit |
|---|---|---|---|
| Wrong image tag | `ImagePullBackOff` | `set_image` | Same app only, never `latest` |
| Not enough memory | `OOMKilled` | `set_memory` | Never above 512Mi |
| Bad release | `CrashLoopBackOff` | `rollback` | Previous version only |

For anything else, it should explain what it found and change nothing.

## Try it

You need Docker, [kind](https://kind.sigs.k8s.io), kubectl, Python 3 and [Ollama](https://ollama.com).
There are no Python packages to install.

```bash
kind create cluster --name ask-first
kubectl create namespace demo
kubectl create namespace agents
kubectl create deployment shop -n demo --image=nginx:1.27
kubectl apply -f rbac.yaml
ollama pull llama3.2
```

Break the app in one of three ways:

```bash
kubectl patch deployment shop -n demo --patch-file break/image.yaml
kubectl patch deployment shop -n demo --patch-file break/memory.yaml
kubectl patch deployment shop -n demo --patch-file break/crash.yaml
```

Wait until `kubectl get pods -n demo` shows the error, then run:

```bash
python3 approve.py
```

Fix one problem before you create the next, so that a rollback has a healthy version to go back to.
To use another model, run `MODEL=qwen2.5:7b python3 approve.py`.

See Kubernetes itself stop the agent:

```bash
kubectl delete deployment shop -n demo --as=system:serviceaccount:agents:investigator
```

Run the tests for the safety checks:

```bash
python3 -m unittest
```

## See it work

**1. Kubernetes blocks the agent from deleting anything**

**2. The agent finds the problem and suggests a fix**

**3. Nothing changes until I type yes**

<img width="2908" height="870" alt="2-approve"<img width="2926" height="680" alt="1-investigate" src="https://github.com/user-attachments/assets/dfaa897f-eb4d-4194-8d9d-a1c35ae86661" />
<img width="2908" height="870" alt="2-approve" src="https://github.com/user-attachments/assets/ac59cfe8-e8c6-434d-85a2-67a358b7ffe9" />





## Limits

- This is a lab project, not something to run in production.
- The scripts use your own login and act as each identity with `--as`.
  A real setup would give each agent its own short-lived token.
- It looks after one deployment, `shop`.

## Next

- Audit logs that show which identity did what
- Approval from Slack
- Comparing a local model with the Claude API
