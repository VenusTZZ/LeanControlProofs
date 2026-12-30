module

public import Mathlib.Basic.Real.Basic

/-! Shared model for the public task and the state-feedback case study. -/

@[expose] public section

namespace LeanControlProofs.StateFeedback

abbrev State := ℝ × ℝ

def plant (x : State) (u : ℝ) : State := (2 * x.1 + u, 0)

def feedback (x : State) : ℝ := -2 * x.1 + 2 * x.2

def closedLoop (x : State) := plant x (feedback x)

/-- Quadratic form of the symmetric diagonal matrix diag(1, 16). -/
def energy (x : State) : ℝ := x.1 ^ 2 + 16 * x.2 ^ 2

end LeanControlProofs.StateFeedback
