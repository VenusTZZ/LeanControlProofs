import Mathlib.Algebra.Order.Archimedean.Real.Basic
import Mathlib.Tactic.Linarith

/-!
Independent discrete exercises for the research note in FAS.md.
The relation may include sensor uncertainty. Only realizable observations impose constraints.
-/

namespace FASBoundaries

/-- A single command per observation must belong to every compatible state's interval. -/
theorem common_command_iff {X Y : Type*} (obs : X → Y → Prop) (lo hi : X → ℝ) :
    (∃ K : Y → ℝ, ∀ x y, obs x y → lo x ≤ K y ∧ K y ≤ hi x) ↔
    ∀ x z y, obs x y → obs z y → lo x ≤ hi z := by
  constructor
  · rintro ⟨K, hK⟩ x z y hx hz
    exact (hK x y hx).1.trans (hK z y hz).2
  · intro h
    let L (y : Y) : Set ℝ := {a | ∃ x, obs x y ∧ lo x = a}
    refine ⟨fun y => sSup (L y), ?_⟩
    intro x y hx
    have mem : lo x ∈ L y := ⟨x, hx, rfl⟩
    have upper : ∀ a ∈ L y, a ≤ hi x := by
      rintro _ ⟨z, hz, rfl⟩
      exact h z x y hz hx
    exact ⟨le_csSup ⟨hi x, upper⟩ mem, csSup_le ⟨lo x, mem⟩ upper⟩

/-- The two extreme disturbances suffice, even if the resulting interval is empty. -/
theorem robust_step_iff (f b t u U r d : ℝ) (hb : 0 < b) (hd : 0 ≤ d) :
    (|u| ≤ U ∧ ∀ w : ℝ, |w| ≤ d → |f + b * u + w - t| ≤ r) ↔
    max (-U) ((t - f - r + d) / b) ≤ u ∧ u ≤ min U ((t - f + r - d) / b) := by
  rw [abs_le, max_le_iff, le_min_iff, div_le_iff₀ hb, le_div_iff₀ hb, mul_comm u b]
  constructor
  · rintro ⟨⟨hl, hu⟩, hw⟩
    have left := (abs_le.mp (hw (-d) (by rw [abs_neg, abs_of_nonneg hd]))).1
    have right := (abs_le.mp (hw d (abs_of_nonneg hd).le)).2
    exact ⟨⟨hl, by linarith⟩, hu, by linarith⟩
  · rintro ⟨⟨hl, hmin⟩, hu, hmax⟩
    refine ⟨⟨hl, hu⟩, ?_⟩
    intro w hw
    obtain ⟨hw₁, hw₂⟩ := abs_le.mp hw
    exact abs_le.mpr ⟨by linarith, by linarith⟩

/-- Exact zero-false-alarm threshold for a single residual with bounded additive error.
At equality the nominal and faulty observations share a midpoint. -/
theorem residual_detection_iff (D F : ℝ) (hD : 0 ≤ D) (hF : 0 ≤ F) :
    (∃ alarm : ℝ → Prop,
      (∀ e, |e| ≤ D → ¬ alarm e) ∧
      (∀ f e, F ≤ |f| → |e| ≤ D → alarm (f + e))) ↔ 2 * D < F := by
  constructor
  · rintro ⟨alarm, quiet, detect⟩
    by_contra! h
    have hm : |F / 2| ≤ D := abs_le.mpr ⟨by linarith, by linarith⟩
    have ha := detect F (-(F / 2)) (abs_of_nonneg hF).ge (by rwa [abs_neg])
    rw [show F + -(F / 2) = F / 2 by linarith] at ha
    exact quiet _ hm ha
  · intro gap
    refine ⟨fun z => D < |z|, fun _ he => not_lt.mpr he, ?_⟩
    intro f e hf he
    have triangle := abs_sub (f + e) e
    rw [add_sub_cancel_right] at triangle
    change D < |f + e|
    linarith

/-- A noisy measurement and a bounded actuator impose separate sharp feasibility tests.
A static command keeps the entire closed interval invariant for every admissible error. -/
theorem invariant_radius_iff (a R ε d U : ℝ) (ha : 0 ≤ a) (hR : 0 ≤ R)
    (hε : 0 ≤ ε) (hd : 0 ≤ d) (hU : 0 ≤ U) :
    (∃ K : ℝ → ℝ, ∀ x y : ℝ, |x| ≤ R → |y - x| ≤ ε →
      |K y| ≤ U ∧ ∀ w : ℝ, |w| ≤ d → |a * x + K y + w| ≤ R) ↔
    a * R + d ≤ R + U ∧ a * min R ε + d ≤ R := by
  let obs (x y : ℝ) := |x| ≤ R ∧ |y - x| ≤ ε
  let lo (x : ℝ) := max (-U) (-a * x - R + d)
  let hi (x : ℝ) := min U (-a * x + R - d)
  have step (x u : ℝ) :
      (|u| ≤ U ∧ ∀ w : ℝ, |w| ≤ d → |a * x + u + w| ≤ R) ↔
      lo x ≤ u ∧ u ≤ hi x := by
    simpa only [lo, hi, one_mul, sub_zero, zero_sub, div_one, neg_mul] using
      robust_step_iff (a * x) 1 0 u U R d zero_lt_one hd
  simp_rw [step]
  change (∃ K : ℝ → ℝ, ∀ x y, |x| ≤ R → |y - x| ≤ ε → lo x ≤ K y ∧ K y ≤ hi x) ↔ _
  simp only [← and_imp]
  rw [common_command_iff obs lo hi]
  constructor
  · intro h
    -- At the positive endpoint the actuator must be able to oppose the drift.
    have edge : obs R R := ⟨(abs_of_nonneg hR).le, by simpa using hε⟩
    have sat := (le_min_iff.mp (max_le_iff.mp (h R R R edge edge)).1).2
    -- The two opposite states can both generate the observation zero.
    let m := min R ε
    have hm : 0 ≤ m := le_min hR hε
    have hmR : |m| ≤ R := (abs_of_nonneg hm).le.trans (min_le_left _ _)
    have hmε : |m| ≤ ε := (abs_of_nonneg hm).le.trans (min_le_right _ _)
    have minus : obs (-m) 0 := ⟨by rwa [abs_neg], by simpa using hmε⟩
    have plus : obs m 0 := ⟨hmR, by simpa using hmε⟩
    have overlap := (le_min_iff.mp (max_le_iff.mp (h (-m) m 0 minus plus)).2).2
    change _ ∧ a * m + d ≤ R
    constructor <;> linarith
  · rintro ⟨sat, overlap⟩ x z y ⟨hx, hyx⟩ ⟨hz, hyz⟩
    obtain ⟨xl, xu⟩ := abs_le.mp hx
    obtain ⟨zl, zu⟩ := abs_le.mp hz
    obtain ⟨_, yx⟩ := abs_le.mp hyx
    obtain ⟨zy, _⟩ := abs_le.mp hyz
    have width : (z - x) / 2 ≤ min R ε := le_min (by linarith) (by linarith)
    dsimp [lo, hi]
    rw [max_le_iff, le_min_iff, le_min_iff]
    exact ⟨⟨by linarith, by linarith [mul_le_mul_of_nonneg_left zu ha]⟩,
      by linarith [mul_le_mul_of_nonneg_left xl ha],
      by linarith [mul_le_mul_of_nonneg_left width ha]⟩

#print axioms invariant_radius_iff
#print axioms common_command_iff
#print axioms robust_step_iff
#print axioms residual_detection_iff

end FASBoundaries
