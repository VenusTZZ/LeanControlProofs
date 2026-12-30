module

public import LeanControlProofs.FeedbackModel
public import Mathlib.Tactic.Linarith
public import Mathlib.Tactic.NormNum
public import Mathlib.Tactic.Ring

open LeanControlProofs.StateFeedback

public theorem LeanControlProofs.StateFeedback.optimal_energy_factor :
    ∀ q : ℝ, (∀ x : State, energy (closedLoop x) ≤ q * energy x) ↔ 1 / 4 ≤ q := by
  intro q
  constructor
  · intro h
    specialize h (0, 1)
    norm_num [energy, closedLoop, plant, feedback] at h
    linarith
  · intro hq x
    have hx : 0 ≤ energy x := by
      unfold energy
      linarith [sq_nonneg x.1, sq_nonneg x.2]
    calc
      energy (closedLoop x) ≤ 1 / 4 * energy x := by
        dsimp [energy, closedLoop, plant, feedback]
        linarith [sq_nonneg x.1]
      _ ≤ q * energy x := mul_le_mul_of_nonneg_right hq hx
