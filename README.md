# Project: `PyDataOnly`

Verified Python Data-Nodes: Frictionless configuration with build-time security guarantees.

```
.
├── CITATION.cff
├── LICENSE
├── README.md
├── pydataonly_infographic.png
├── pyproject.toml
├── src
│   └── py_dataonly
│       ├── __init__.py
│       ├── __main__.py
│       └── data_only.py
└── tests
    ├── cases
    │   ├── safety_complexity.py
    │   ├── safety_fstring_bomb.py
    │   ├── safety_negative_shift.py
    │   ├── safety_string_bomb.py
    │   ├── strict_call.py
    │   ├── strict_loop.py
    │   ├── valid_fstring.py
    │   ├── valid_injection.py
    │   ├── valid_math.py
    │   ├── valid_nested.py
    │   └── warning_poison.py
    └── test_engine.py
```

### 1. The Philosophy: The Stateless Verifier

Python acts as a monolithic interpreter, typically treating every file as a Turing-complete script. This forces a false dichotomy: use Python and risk safety/complexity, or use JSON/YAML and lose ergonomics (math, variables, formatting).

**We reject this choice.**

`PyDataOnly` is not a sandbox; it is a **Stateless Verifier**. It creates a formal boundary between "The Definition" (the config file) and "The State" (the application).

Ideally, the Python binary should act as a common interface for both, switching engines based on intent:
`python --data-only config.py`

### 2. The Core Theorem: Grammar as Security

Attempting to sandbox a dynamic language at runtime violates **Rice's Theorem** (any non-trivial property of program behavior is undecidable). Therefore, we do not inspect behavior; we restrict the **Grammar**.

`PyDataOnly` rejects the control structures (loops, recursion, jumps) and evaluation mechanisms (function calls, imports) that allow for Turing completeness. This guarantees the file is a **Directed Acyclic Graph (DAG)** of literals and operations.

### 3. The Smuggler's Contract: Verification Over Trust

The defining feature of `PyDataOnly` is its ability to separate the **Safety of the Logic** from the **Trust of the Data**.

We do not attempt to validate the variables you inject into the script. That is a fool's errand. Instead, we certify the "Machine" that processes them.

`PyDataOnly` acts as the **Stateless Verifier** that mediates the relationship between the Host (Trusted) and the Source (Untrusted).

1. **The Source (Script):** A data-only script agrees to the rules of being PyDataOnly compliant. By its existence and following the restrictions it is a valid configuration.
2. **The Verifier (PyDataOnly):** Mathematically **Proves** this claim. It inspects the AST to guarantee the file is a Directed Acyclic Graph (DAG) with bounded complexity.

When `PyDataOnly` successfully validates a file, it establishes a formal contract:

> *"I (the Verifier) certify that this script is a Directed Acyclic Graph. I certify that its internal operations do not exceed complexity limits . I make no claims about the variables you pass it, only that it will combine them exactly as defined."*

This allows for **Safe Context Injection** (or "Smuggling"). You can pass powerful objects from your core engine into the script. The script can reference and arrange them, but because the Verifier has proven the absence of control flow, the script cannot exploit them to trigger infinite loops, fork bombs, or unexpected side effects.

#### Use Case: The Modding Engine

Consider a game engine that allows community mods.

1. **The Core (Standard Python):** You write the trusted game engine. You expose powerful objects.
2. **The Mod (PyDataOnly):** A modder submits a config file to tweak game balance.

```python
# mod_balance.py - Submitted by an untrusted user
# Claim: "I am safe. I only deal with data"
# Proof: PyDataOnly confirms this is a DAG before execution.

difficulty_multiplier = 1.5
final_damage = BASE_DAMAGE * difficulty_multiplier
boss_name = f"Echo of {CURRENT_BOSS}"

```

#### 3.1 Automated Poison Defense (The Smuggler's Contract)

The key semantic risk in context injection is the "Poisoned Chalice"—an untrusted script overwriting host-injected values (e.g., Host injects `MAX_RETRIES = 5`, Script assigns `MAX_RETRIES = 0`).

`PyDataOnly` automates the defense through an **Immutable Token List**:

* **Host Authority:** The `load()` function automatically treats all keys in the `context` as **Protected Tokens**.
* **Static Rejection:** If the script attempts to re-assign or shadow a protected name (via `Assign`, `AnnAssign`, or `AugAssign`), the verifier triggers a `StrictPolicyError` before execution.

**[TODO] Future State: Automated Dependency Discovery**
 * **The Suspect Manifest:** Future versions will automatically generate a manifest of all **Undefined Symbols** (variables used but not defined within the script) before execution.
* **Namespace Exhaustion Audit:** This will allow the Host to inspect exactly what "Suspects" the script is attempting to access, rather than manually defining a whitelist.

#### 3.2 The Mechanics of Integration (The Chain of Trust)

To understand how this functions in a real application, consider a project where the **Host** (Trusted) and the **Source** (Verified) coexist as standard Python files:

```text
.
├── main.py    # The Trusted Host (Application Logic)
└── config.py  # The Verified Source (Data & Expressions)

```

##### Step 1: The Ingestion Gate

We perform a static check on the file during the CD/CI ingestion or upload process:

```bash
# Returns exit code 0 if verified, non-zero otherwise
python -m py_dataonly verify config.py

```

If it fails, the deployment pipeline halts. If it passes, `PyDataOnly` has mathematically certified that `config.py` contains no control flow or imports—it is a safe **Directed Acyclic Graph (DAG)**.

##### Example A: Verified Imports

Once the file has been promoted to a "Trusted" directory via the ingestion gate, you can use standard imports with the assurance that no side effects (like network calls or disk writes) occur during the binding.

```python
# config.py
my_var = "hello"

# main.py
# After verification, we treat this as safe, side-effect-free code.
from config import *
print(my_var)  # Prints "hello"

```

##### Example B: Contextual Smuggling (The Power Move)

This allows you to reference Host-provided variables directly within the verified script.

```python
# config.py
# References 'my_var' which is injected/protected by the Host
transform_result = f"{my_var} world!"

# main.py
my_var = "hello"
from config import * print(transform_result) # Prints "hello world!"

```

> **[TODO] Upcoming Feature: Automated Dependency Discovery**
> Currently, the Host must manually specify which tokens are protected in the `context`. A future update will allow the Verifier to automatically generate a "Suspect List" of all undefined variables. This will let the Host audit exactly which external symbols the script is attempting to access before execution. The example presumes `my_var` is okay for `config.py` to use and that idea is reinforced because we can easily verify that. But reality is much different and requires such an audit.


### 4. Theory of Bounded Evaluation (Decidability vs. Complexity)

A common error in language when discussing this topic is conflating **Decidability** (Can we prove it halts?) with **Complexity** (Will it crash the server?).

* **Decidability:** Because `PyDataOnly` forbids loops and recursion, the language is **Primitive Recursive**. It is guaranteed to halt. The "Halting Problem" does not apply here.
* **Complexity:** The remaining risk is **Resource Exhaustion** (e.g., `9 ** 9999999`). This is not a logic problem; it is a math problem.

**The Solution: Recursive Constant Folding**
Because the code is a guaranteed Directed Acyclic Graph (DAG), `PyDataOnly` performs **Recursive Constant Folding**. It traverses the tree and pre-calculates mathematical expressions and f-string lengths.

* **Pre-emptive Rejection:** If a folded result (like a massive string multiplication or exponent) exceeds defined safety thresholds, the file is rejected deterministically.
* **Runtime Parity:** This catches "bombs" (e.g., `f"{'a'*10**8}"`) before they ever hit the standard Python runtime.

### 5. The "Starlark Gap"

The industry has previously attempted to solve this with **Starlark** (used by Bazel/Buck). Starlark achieves safety by shipping a completely separate interpreter.

While effective, this introduces a **"Toolchain Wall"**:

* **Fragmentation:** You cannot run Starlark with the standard `python` binary.
* **Drift:** It creates a dialect that drifts from Python standards, requiring separate parsers.

**`PyDataOnly` closes this gap.** It uses the standard Python AST parser already installed on your system. It is not a new language; it is a **Standard Compliance Mode** for the language you already have.

![visualization of the tool chain sprawl before PyDataOnly and cleanup after](pydataonly_infographic.png)

### 6. Load Example

```python
from py_dataonly import data_only

# The Host Context (Now automatically protected)
ctx = {"BASE": 100}

try:
    # If mod.py contains "BASE = 0", this raises StrictPolicyError
    mod = data_only.load("mod.py", context=ctx)
    print(mod["final_score"])
except data_only.StrictPolicyError as e:
    print(f"Contract Violation: {e}")

```

### 7. Security: The "Clean Room" Protocol

For high-security or high-performance environments, verification should not happen at runtime. It should happen at **Ingestion Time**, creating a physical or logical separation between unverified and verified code.

#### The Workflow: Build-Time Promotion

Instead of verifying the file every time your application loads, you use a **Gatekeeper Process** (e.g., CI/CD pipeline, upload handler) to certify the script before it reaches your production environment.

1. **The Gatekeeper:** Runs `python -m py_dataonly verify incoming/config.py`.
2. **The Promotion:** If the exit code is `0`, the file is moved from an untrusted "staging" area to a **Trusted Directory** (e.g., `src/plugins/`).
3. **The Production Runtime:** The application simply imports the file as a standard Python module from the Trusted Directory.

#### Why this is a Robust Standard:

* **Predictable Overhead:** Your production app avoids the CPU cost of repeating the AST walk on every load.
* **Minimal Dependencies:** Your production environment **does not necessarily need `PyDataOnly` installed** if the verification happened upstream in the pipeline.
* **Isolated Risk:** The verification logic executes in a throwaway or restricted environment (the CI runner), not inside your core application process.

```bash
# Example CI Step:
# 1. Audit the grammar and complexity
python -m py_dataonly verify incoming/config.py

# 2. If successful, promote to the production path:
if [ $? -eq 0 ]; then
    cp incoming/config.py production/configs/
fi

```

## License

MIT — Copyright (c) 2026 Dale Spencer | Texas Data Safe.
Feel free to use this in open-source or commercial projects; please retain credit to the authors.

## Contributing

Issues and PRs welcome. Please include:
* A failing test case for bugs.
* Before/after examples for behavior changes.

> **Note on Packaging:** This project is currently used for internal "Texas Data Safe" projects and is not yet published as a formal package on PyPI. If you have an interest in using `PyDataOnly` as a managed dependency, please open an issue to signal interest; I am happy to publish a stable release if there is community demand.

## Project Metadata

* **Version:** 1.1.0
* **License:** MIT
* **Citation:** Spencer, D. (2026). py-dataonly (Version 1.1.0). Texas Data Safe.