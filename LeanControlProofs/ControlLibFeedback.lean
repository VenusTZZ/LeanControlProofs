module

public import LeanControlProofs.StateFeedback
public import ControlLib.LinearSystems.Discrete
public import ControlLib.Stability.Discrete.LyapunovTheorems
public import Mathlib.LinearAlgebra.Matrix.Notation
import Mathlib.Tactic.FinCases
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

/-! The state-feedback example as a ControlLib discrete linear system. -/

@[expose] public section

namespace LeanControlProofs.StateFeedback

open LinearSystems
open scoped Matrix

noncomputable section

/-- Full state output, scalar input, and no direct feedthrough. -/
def system : DiscreteLTI (Fin 2) (Fin 1) (Fin 2) ℝ where
  A := !![2, 0; 0, 0]
  B := !![1; 0]
  C := 1
  D := 0

/-- Set the external input to zero after closing the loop with u = Kx. -/
def controlled := (system.stateFeedback !![-2, 2]).zeroInput

def coords (x : Fin 2 → ℝ) : State := (x 0, x 1)

/-- The matrix feedback law induces exactly the original coordinate update. -/
theorem feedback_step (k : ℕ) (x : Fin 2 → ℝ) :
    coords (controlled.F k x ()) = closedLoop (coords x) := by
  rw [closedLoop_eq]
  simp [coords, controlled, DiscreteLTI.zeroInput, DiscreteLTV.zeroInput,
    DiscreteLTV.toDiscreteSystem, system, dotProduct, Fin.sum_univ_two]

-- ControlLib's function space carries the maximum norm, not Euclidean length.
private theorem max_bounds (x : Fin 2 → ℝ) :
    ‖x‖ ^ 2 ≤ energy (coords x) ∧ energy (coords x) ≤ 17 * ‖x‖ ^ 2 := by
  have h (i : Fin 2) : (x i) ^ 2 ≤ ‖x‖ ^ 2 := by
    simpa [Real.norm_eq_abs] using
      pow_le_pow_left₀ (norm_nonneg (x i)) (norm_le_pi_norm x i) 2
  change ‖x‖ ^ 2 ≤ (x 0) ^ 2 + 16 * (x 1) ^ 2 ∧ _
  constructor
  · have hmax : ‖x‖ ≤ max |x 0| |x 1| := by
      apply (pi_norm_le_iff_of_nonempty x).mpr
      intro i
      fin_cases i <;> simp [Real.norm_eq_abs]
    have hs := pow_le_pow_left₀ (norm_nonneg x) hmax 2
    rcases max_choice |x 0| |x 1| with he | he <;> rw [he, sq_abs] at hs <;>
      nlinarith [sq_nonneg (x 0), sq_nonneg (x 1)]
  · change (x 0) ^ 2 + 16 * (x 1) ^ 2 ≤ _
    linarith [h 0, h 1]

/-- ControlLib's discrete Lyapunov criterion applied to the zero-input closed loop. -/
theorem controlled_stable : controlled.GloballyExponentiallyStable 0 := by
  apply DiscreteSystem.globallyExponentiallyStable_of_lyapunov
    (f := fun x => controlled.F 0 x ()) (V := fun x => energy (coords x))
    (c₁ := 1) (c₂ := 17) (p := 2) (c₃ := 3 / 4) (fun _ _ => rfl)
    (by norm_num) (by norm_num) (by norm_num) (by norm_num) (by norm_num)
  · intro x
    simpa using (max_bounds x).1
  · intro x
    simpa using (max_bounds x).2
  · intro x
    rw [feedback_step]
    linarith [energy_step (coords x)]

/-- Recover the explicit Euclidean estimate for trajectories starting at any time. -/
theorem trajectory_bound {x : ℕ → Fin 2 → ℝ} {k₀ : ℕ}
    (hx : controlled.IsTrajectoryOn (fun _ => ()) x (Set.Ici k₀)) (n : ℕ) :
    length₂ (coords (x (k₀ + n))) ≤ 4 * (1 / 2 : ℝ) ^ n * length₂ (coords (x k₀)) := by
  have h : Function.Semiconj coords (fun y => controlled.F 0 y ()) closedLoop :=
    feedback_step 0
  rw [hx.eq_iterate (f := fun y => controlled.F 0 y ()) (fun _ _ => rfl) n,
    h.iterate_right n (x k₀)]
  exact closed_exponential _ _

end
end LeanControlProofs.StateFeedback
