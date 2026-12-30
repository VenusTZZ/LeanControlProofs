module

public import LeanControlProofs.FeedbackModel
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.NormNum
public import Mathlib.Tactic.Ring

open LeanControlProofs.StateFeedback

public theorem LeanControlProofs.StateFeedback.optimal_energy_factor :
    ∀ q : ℝ, (∀ x : State, energy (closedLoop x) ≤ q * energy x) ↔ 1 / 4 ≤ q := by
  exact True.intro
