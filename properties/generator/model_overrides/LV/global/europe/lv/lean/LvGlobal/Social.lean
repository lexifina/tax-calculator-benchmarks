import LvGlobal.Pit

/-!
# LV 2025: employer social contributions (2200) and payroll taxes (3000)

Source: the dated statute quotes carried by the 1.x model's parameters (`lean/LvTax/Params.lean`, vendored, sha256 in VENDORED.sha256).
* LvTax.Params: VSAOI 18. panta 1. daļa "34,09 procenti, no kuriem 23,59 procentus maksā darba devējs un 10,50 procentus — darba ņēmējs"
* `maxObject`: "105 300 euro"
-/

namespace LvGlobal.Social
open TaxKernel TaxKernel.Global

def c0 : Contribution := { name := "VSAOI (darba devējs)", sched := Schedule.flat 2359, ceiling := 105300 }

def ordinaryStatute : String :=
  "VSAOI likums 18. pants 1. daļa: 23,59 % darba devējs; maksimālais objekts 105 300 euro"

def contribs : List (Contribution × Oecd × String) :=
  [(c0, .sscEmployer, ordinaryStatute)]

/-- `lvEmployerPensionClass` states the applicable awarded pension class for the wage period.
Pension income alone does not establish this class. -/
def householdRule (adult : Adult) (input : Lean.Json) : Contribution × String :=
  match strField input "lvEmployerPensionClass" with
  | "servicePension" | "stateSpecialDisabilityPension" =>
    ({ c0 with sched := Schedule.flat 2194 }, -- MK noteikumi Nr. 786, 4. punkts (2025, 2026): "attiecīgi 21,94 % un 9,76 %"
      "VSAOI likums 20. panta 3. daļas 2. punkts; MK noteikumi Nr. 786, 4. punkts")
  | "stateOldAgePension" =>
    ({ c0 with sched := Schedule.flat 2077 }, -- MK noteikumi Nr. 786, 3. punkts (2025, 2026): "attiecīgi 20,77 % un 9,25 %"
      "VSAOI likums 20. panta 3. daļas 1. punkts; MK noteikumi Nr. 786, 3. punkts")
  | _ =>
    -- MK Nr. 786, 3. punkts: "darba ņēmējam, kurš sasniedzis vecumu, kas dod tiesības saņemt valsts vecuma pensiju";
    -- Par valsts pensijām 11(1): "sasnieguši 65 gadu vecumu". Aged 66 or more: age reached before the year began.
    -- Aged 65: birth date not given, so the ordinary rate stays.
    if adult.age ≥ 66 then
      ({ c0 with sched := Schedule.flat 2077 }, -- MK noteikumi Nr. 786, 3. punkts (2025, 2026): "attiecīgi 20,77 % un 9,25 %"
        "VSAOI likums 20. panta 3. daļas 1. punkts; MK noteikumi Nr. 786, 3. punkts; Par valsts pensijām 11. panta 1. daļa (age 66 or more)")
    else (c0, ordinaryStatute)

/-- Employee share (basis points) that goes with the employer rate of `householdRule`: MK Nr. 786 3. and 4. punkts
("attiecīgi 20,77 % un 9,25 %", "attiecīgi 21,94 % un 9,76 %"); ordinary VSAOI 18(1): "10,50 procentus". -/
def employeeRate (adult : Adult) (input : Lean.Json) : Int :=
  match strField input "lvEmployerPensionClass" with
  | "servicePension" | "stateSpecialDisabilityPension" => 976
  | "stateOldAgePension" => 925
  | _ => if adult.age ≥ 66 then 925 else 1050

def annualMinimum (year : Nat) : Int :=
  if year == 2025 then 12 * 740 -- MK Nr. 656, 2. punkts (2025): “ir 740 euro”
  else if year == 2026 then 12 * 780 else 0 -- MK Nr. 656, 2. punkts (2026): “ir 780 euro”

def minimumShortfall (g : CanonGlobal) (adult : Adult) (input : Lean.Json) : Int :=
  -- VSAOI 20⁴(1) "Ja persona ir ... vienlaikus darba ņēmēja un pašnodarbinātā, personai deklarētos
  -- obligāto iemaksu objektus summē", (2) the employer pays on the difference for an employee "kurš vienlaikus ir
  -- pašnodarbinātais" too (2025-07-01 and 2026 texts): self-employment no longer exempts; its object (a profit, a loss
  -- counts 0) is added to the wages.
  if g.entity != .household || adult.wages ≤ 0 || adult.pension != 0 ||
     adult.age ≥ 65 || strField input "lvEmployerPensionClass" != "" || -- Pensiju likums 11(1): “sasnieguši 65 gadu vecumu”; VSAOI 20⁴(4)(2)
     (g.household.bool? "lvPensioner").getD false || boolField input "lvMinimumContributionExempt" ||
     !(boolField input "lvEmployerRegularFullYear" true) ||
     (!g.household.children.isEmpty && (input.getObjVal? "lvMinimumContributionExempt" >>= Lean.Json.getBool?).toOption.isNone)
  then 0 else max 0 (annualMinimum g.year - adult.wages - max 0 adult.selfEmployment) -- VSAOI 20⁴(1)–(6),(10): “minimālo obligāto iemaksu objektu gadam”

def minimumScope (g : CanonGlobal) : List String :=
  if g.entity == .household && g.household.adults.any (fun adult => 0 < adult.wages && adult.wages < annualMinimum g.year) then
    ["VSAOI 20⁴: annual liability, not quarterly cash. Default: all year at one domestic employer, equal monthly wages, full insurance, no excluded days. Set adult.lvEmployerRegularFullYear=false for other employment patterns (supplement not estimated); adult.lvMinimumContributionExempt states a statutory exemption. With children, its status must be supplied. Mixed earnings and special insurance classes are not estimated."]
  else []

/-- On the household's wages: each adult, each contribution (borne by the employer). -/
def householdCharges (g : CanonGlobal) : List Charge :=
  if g.entity == .company then [] else
  let adultInputs := arrField g.household.raw "adults"
  (g.household.adults.zipIdx.filter (fun (adult, _) => 0 < adult.wages)).flatMap fun (adult, index) =>
    let input := adultInputs[index]?.getD .null
    let (contribution, statute) := householdRule adult input
    let event := s!"adult {index + 1}"
    let ordinary := charge .sscEmployer contribution.name adult.wages id contribution.amount
      (event := event) (level := .social) (bearer := .employer) (statute := statute)
    -- Solidaritātes nodokļa likums 3. pants (object: income above the maximum), 6.1 pants "Nodokļa likme ir 25 procenti",
    -- 6.2 pants 1. un 3. daļa: employee keeps the contribution rate, the employer ends at 25 % less the employee rate.
    let solidBase : Int := max 0 (adult.wages - 105300)
    let solid : List Charge :=
      if solidBase ≤ 0 then [] else
      [charge .sscEmployer "Solidaritātes nodoklis (darba devējs)" solidBase id
        (fun base => contribution.round.ofTicks (base * (2500 - employeeRate adult input)))
        (event := event) (level := .social) (bearer := .employer)
        (statute := "Solidaritātes nodokļa likums 3., 5., 6.1 un 6.2 pants: 25 % less the employee's contribution rate")] ++
      -- OWN3 2026-11-29: the employee's share, tax year 2025. Solidaritātes nodokļa likums (likumi.lv 278636, redakcija
      -- 2025-07-01) 5. pants: «Nodokļa maksātāji ir darba devēji, darba ņēmēji ...»; 6.2 pants (1): «Nodokļa objektam taksācijas
      -- periodā piemēro tādu pašu valsts sociālās apdrošināšanas obligāto iemaksu likmi ... kā obligāto iemaksu objektam»;
      -- (3): «Pārmaksātā nodokļa atmaksa tiek veikta tikai darba devējam». The 1.x 2025 line computes this share
      -- (`solidarityTaxEmployee`, already in its IIN deductions) but leaves it out of `employeeSocial`; the 2026 key has it
      -- in `employeeSocial` (Y2026/Pit/Basic.lean), so it is charged here for 2025 only.
      (if g.year == 2025 then
        [charge .sscEmployee "Solidaritātes nodoklis (darba ņēmējs)" solidBase id
          (fun base => contribution.round.ofTicks (base * employeeRate adult input))
          (event := event) (level := .social)
          (statute := "Solidaritātes nodokļa likums 3., 5., 6.1 un 6.2 pants (1), (3): the employee keeps the contribution rate on income above the maximum object")]
      else [])
    let gap := minimumShortfall g adult input
    if gap ≤ 0 then ordinary :: solid else
      ordinary :: solid ++ [charge .sscEmployer "Minimālās obligātās iemaksas" gap id
        (fun base => contribution.round.ofTicks (contribution.ticks adult.wages + base * 3409) - ordinary.due) -- VSAOI 18(1): “34,09 procenti”; 20⁴(2): “no saviem līdzekļiem veic darba devējs”
        (event := event) (level := .social) (bearer := .employer) (statute := "VSAOI 18. panta pirmā daļa, 20.⁴ panta pirmā–sestā un desmitā daļa; MK Nr. 656 2. punkts")]

/-- On a company's payroll, spread evenly over its employees (ceilings per employee). -/
def companyCharges (g : CanonGlobal) : List Charge :=
  if g.entity != .company || g.company.payroll ≤ 0 then [] else
  let n : Int := max 1 (g.company.employees : Int)
  let avg := g.company.payroll / n
  contribs.map fun (c, o, st) =>
    charge o c.name g.company.payroll id (fun _ => n * c.amount avg) (event := "payroll") (level := .social)
      (statute := st)

set_option linter.unusedVariables false in
def families : List Family :=
  [{ name := "2200/3000 employer contributions", covers := [.sscEmployer],
     run := fun args g prev =>
       householdCharges g ++ companyCharges g }]

def absent : List Absent :=
  []

def notes : List String := ["LV 2200/3000: VSAOI likums (2025 redaction, via the 1.x model)"]

set_option linter.unusedVariables false in
def unsupported (args : List String) (g : CanonGlobal) : List String :=
  minimumScope g ++ (if g.household.adults.any (fun a => 105300 < a.wages) then ["solidarity tax on wages above 105 300 euro (Solidaritātes nodokļa likums): wages of one adult only; other VSAOI objects of the same person (self-employment) are not added to the maximum object"] else [])
  ++ (if g.entity == .company && g.company.payroll > 0 then ["company payroll spread evenly over its employees (per-employee ceilings applied to the average wage)"] else [])

#guard c0.amount 50000 == 11795
#guard c0.amount 200000 == 24840

end LvGlobal.Social
