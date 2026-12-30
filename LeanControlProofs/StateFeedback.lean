module

public import Mathlib.Analysis.Real.Sqrt
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

/-! A two-state feedback example. All definitions are local to this case study. -/

@[expose] public section

namespace LeanControlProofs.StateFeedback

abbrev State := ℝ × ℝ

def plant (x : State) (u : ℝ) : State := (2 * x.1 + u, 0)

def feedback (x : State) : ℝ := -2 * x.1 + 2 * x.2

def openLoop (x : State) := plant x 0

def closedLoop (x : State) := plant x (feedback x)

theorem closedLoop_eq (x : State) : closedLoop x = (2 * x.2, 0) := by
  ext <;> simp [closedLoop, plant, feedback]

-- The default product norm is the max norm. Here we use Euclidean length.
noncomputable def length₂ (x : State) : ℝ := Real.sqrt (x.1 ^ 2 + x.2 ^ 2)

theorem length₂_sq (x : State) : length₂ x ^ 2 = x.1 ^ 2 + x.2 ^ 2 :=
  Real.sq_sqrt (by positivity)

private theorem onAxis (a : ℝ) (ha : 0 ≤ a) : length₂ (a, 0) = a := by
  simp [length₂, Real.sqrt_sq ha]

private theorem open_orbit (a : ℝ) (k : ℕ) :
    openLoop^[k] (a, 0) = ((2 : ℝ) ^ k * a, 0) := by
  induction k with
  | zero => simp
  | succ k ih =>
    rw [Function.iterate_succ_apply', ih]
    simp [openLoop, plant, pow_succ]
    ring

/-- For the fixed radius 1, an arbitrarily small perturbation escapes. -/
theorem open_unstable (δ : ℝ) (hδ : 0 < δ) :
    ∃ x : State, length₂ x < δ ∧ ∃ k : ℕ, 1 < length₂ (openLoop^[k] x) := by
  obtain ⟨k, hk⟩ := pow_unbounded_of_one_lt (1 / (δ / 2)) (by norm_num : (1 : ℝ) < 2)
  refine ⟨(δ / 2, 0), ?_, k, ?_⟩
  · rw [onAxis _ (by positivity)]
    linarith
  · rw [open_orbit, onAxis _ (by positivity)]
    exact (div_lt_iff₀ (by positivity : 0 < δ / 2)).mp hk

/-- Quadratic form of the symmetric diagonal matrix diag(1, 16). -/
def energy (x : State) : ℝ := x.1 ^ 2 + 16 * x.2 ^ 2

def form (x y : State) : ℝ := x.1 * y.1 + 16 * x.2 * y.2

theorem form_symmetric (x y : State) : form x y = form y x := by
  unfold form
  ring

theorem form_self (x : State) : form x x = energy x := by
  unfold form energy
  ring

theorem energy_positive (x : State) (hx : x ≠ 0) : 0 < energy x := by
  unfold energy
  by_cases h : x.1 = 0
  · have h₂ : x.2 ≠ 0 := fun hz => hx (Prod.ext h hz)
    positivity
  · positivity

theorem energy_bounds (x : State) :
    length₂ x ^ 2 ≤ energy x ∧ energy x ≤ 16 * length₂ x ^ 2 := by
  rw [length₂_sq]
  unfold energy
  constructor <;> nlinarith [sq_nonneg x.1, sq_nonneg x.2]

theorem energy_step (x : State) : energy (closedLoop x) ≤ 1 / 4 * energy x := by
  rw [closedLoop_eq]
  unfold energy
  dsimp
  nlinarith [sq_nonneg x.1]

/-- At (0,1) the one-step bound is attained, so a smaller factor cannot work. -/
theorem factor_minimal (q : ℝ) (h : ∀ x, energy (closedLoop x) ≤ q * energy x) :
    1 / 4 ≤ q := by
  specialize h (0, 1)
  rw [closedLoop_eq] at h
  norm_num [energy] at h
  linarith

theorem energy_decay (x : State) (k : ℕ) :
    energy (closedLoop^[k] x) ≤ (1 / 4 : ℝ) ^ k * energy x := by
  induction k with
  | zero => simp
  | succ k ih =>
    rw [Function.iterate_succ_apply', pow_succ', mul_assoc]
    exact (energy_step _).trans (mul_le_mul_of_nonneg_left ih (by norm_num))

theorem closed_exponential (x : State) (k : ℕ) :
    length₂ (closedLoop^[k] x) ≤ 4 * (1 / 2 : ℝ) ^ k * length₂ x := by
  have h := (energy_bounds (closedLoop^[k] x)).1.trans (energy_decay x k)
  have bound := h.trans (mul_le_mul_of_nonneg_left (energy_bounds x).2 (by positivity))
  have factor : (1 / 4 : ℝ) ^ k = ((1 / 2 : ℝ) ^ k) ^ 2 := by
    rw [← pow_mul, mul_comm k, pow_mul]
    norm_num
  rw [factor] at bound
  have hnonneg : 0 ≤ length₂ x := Real.sqrt_nonneg _
  nlinarith [show 0 ≤ 4 * (1 / 2 : ℝ) ^ k * length₂ x by positivity]

/-- The identity matrix fails even though the closed loop is stable. -/
theorem identity_fails (q : ℝ) (hq : q < 1) :
    q * length₂ (0, 1) ^ 2 < length₂ (closedLoop (0, 1)) ^ 2 := by
  rw [closedLoop_eq, length₂_sq, length₂_sq]
  norm_num
  linarith

end LeanControlProofs.StateFeedback
