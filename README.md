# LeanControlProofs

**Project website** · <https://leancontrolproofs.tzz1601677496.workers.dev/>

**English** · [简体中文](README.zh-CN.md) · [Contributing](CONTRIBUTING.md)

LeanControlProofs is an open project for formalizing control theory in Lean 4. Researchers pose questions, people and AI agents write proofs, and GitHub Actions checks each proof against a fixed theorem.

**Current scope** · One public development problem on state feedback. Independent mathematical review is pending. The [planned benchmark](WORK_PLAN.md) has no published scores yet.

## Try the first problem

**Can a stable system double a state's Euclidean length in one step?** Consider this closed-loop map and a weighted energy function.

$$
F(x_1,x_2)=(2x_2,0), \qquad V(x_1,x_2)=x_1^2+16x_2^2.
$$

Starting at $(0,1)$, the system visits $(2,0)$ and then $(0,0)$. The Euclidean length doubles on the first step, while the weighted energy drops from 16 to 4. [DEMO-LYAP-001 v1](https://leancontrolproofs.tzz1601677496.workers.dev/problems/DEMO-LYAP-001/v1/) asks for the smallest real $q$ such that $V(F(x)) \le qV(x)$ for every state $x$.

### Work with your agent

1. Open the [research desk](https://leancontrolproofs.tzz1601677496.workers.dev) and choose **复制 Agent 提示词** (copy agent prompt). Paste it into your coding assistant. The prompt includes the task version and the CLI checksum.
2. Your agent follows the [setup guide](web/get-started.md) on your machine using Python 3.10+, Lean and Lake. It uses your model budget and makes up to three proof attempts. Keep model credentials local.
3. After a local pass, review the proof and the draft produced by [`pr prepare`](docs/Pages.md#生成本地贡献包). You choose whether to publish. Submit only the new `.lean` file and use `PR.md` as the PR description.

Prefer to work by hand? [Export the task](research/README.md) and edit only the proof body in `Solution.lean`.

[Explore ten more development tasks](research/README.md) on discrete dynamics, state feedback, quadratic forms, Lyapunov bounds and counterexamples. Each has a Lean statement and a public reference proof. All await independent review.

The [fully actuated systems track](research/README.md#全驱系统专题) adds three draft problems on noisy output feedback, nonlinear safety and fault detection.

<details>
<summary>See the bound and inspect the Lean proof</summary>

The best factor is $1/4$. We have $V(F(x))=4x_2^2 \le V(x)/4$, with equality at $(0,1)$. The [contributed proof](proofs/DEMO-LYAP-001/v1/agent-energy-bound.lean) establishes both directions. The [full stability proof](LeanControlProofs/StateFeedback.lean) derives the estimate $\lVert x_k\rVert_2 \le 4(1/2)^k\lVert x_0\rVert_2$.

</details>

## How verification works

For a proof PR, the [workflow](.github/workflows/proof.yml) takes the task and checker from the base commit. It accepts a single new proof file for inspection and runs [Lake comparator](research/Comparator.md) in a sandbox. A changed theorem or an unapproved axiom fails verification. Reviewers check the mathematical interpretation, citations and attribution.

<details>
<summary>Build the case study and replay the proofs locally</summary>

Install [elan](https://github.com/leanprover/elan), put `lake` on your PATH and run these commands from the repository root. The first run downloads the pinned toolchain and dependencies.

```bash
lake env lean --version
lake resolve-deps
lake exe cache get \
  Mathlib.Analysis.SpecialFunctions.Pow.Real Mathlib.Analysis.SpecificLimits.Normed \
  Mathlib.Topology.MetricSpace.ProperSpace Mathlib.Analysis.Normed.Group.Uniform \
  Mathlib.LinearAlgebra.Matrix.Notation Mathlib.Tactic.FinCases \
  Mathlib.Tactic.Linarith Mathlib.Tactic.NormNum \
  Mathlib.Tactic.Positivity Mathlib.Tactic.Ring
lake build --wfail
lake env lean checks/Axioms.lean
lake env leanchecker -v LeanControlProofs.StateFeedback
lake env leanchecker -v LeanControlProofs.ControlLibFeedback
```

The final three commands report axiom dependencies and replay the two Lean modules. See the [ControlLib integration notes](docs/ControlLib.md) for the verification record.

</details>

## Sources and software

The [task card](research/tasks/DEMO-LYAP-001/v1/task.json) identifies the [two-state model](LeanControlProofs/FeedbackModel.lean) as a project example. Cite any work you adapt and identify the libraries you actually use in your [contribution](CONTRIBUTING.md#引用与复用).

- [Lean 4 and Lake v4.36.0](https://github.com/leanprover/lean4/tree/v4.36.0) provide the kernel, build system and comparator.
- The mathlib Community. [*The Lean Mathematical Library*](https://doi.org/10.1145/3372885.3373824). CPP 2020. The contributed proof uses [Mathlib v4.36.0](https://github.com/leanprover-community/mathlib4/tree/v4.36.0), including `sq_nonneg`, `mul_le_mul_of_nonneg_right`, `norm_num` and `linarith`.
- Anand Gokhale, George J. Pappas and Francesco Bullo. [*ControlLib: A Formal Library for Control Theory in Lean 4*](https://github.com/AnandGokhale/ControlLib/tree/v1.0). 2026, v1.0.0. The [integration example](LeanControlProofs/ControlLibFeedback.lean) uses its discrete systems, state feedback and Lyapunov criterion. The first contributed proof has no direct ControlLib import.
- [jsonschema 4.26.0](https://github.com/python-jsonschema/jsonschema/tree/v4.26.0) validates task cards during [export](scripts/prepare_task.py).

[Locked dependencies](lake-manifest.json) · [Local pilot API](protocol/README.md) · [Governance](GOVERNANCE.md) · [Apache License 2.0](LICENSE)
