import TaxKernel.World

/-!
# Cambodia: tax on salary (resident and nonresident employees) and the tax on income of sole proprietorships, 2025

Access tier A for the tax and mandatory employee pension contribution.
Pension: official MLVT Sub-Decree 32 (4 March 2021) arts.2-3,5,8-9,33-34;
Sub-Decree 144 (19 August 2021) art.4; Prakas 170 (5 July 2022) cl.2.
Mandatory age scope: Prakas168/2022 art.17 and274/2026 art.13; SD32 art.18(2).
Original quotes, versions and conditions
PDFs, original Khmer quotations, hashes, URLs and conditions
Ordinary wages default to resident covered employment. Explicit adult.taxResident=false selects
ordinary taxable Cambodian-source salary for the nonresident calculation. Residence does not
by itself determine Labour Law pension coverage; that contribution remains separate.
An adult's factual nssfPensionCovered=false excludes wages outside that scheme; public-sector
schemes, voluntary contributions and benefits, and partial-year employment are not computed.
Mandatory contributions end at age60; the annual age field is treated as the status throughout the year.
Both 2025 and 2026 are within the first five-year stage starting 1 October 2022.
Sources:
* Law on Taxation (ច្បាប់ស្តីពីសារពើពន្ធ), promulgated by Royal Kram NS/RKM/0523/004 of 16 May 2023, published by the
  General Department of Taxation (tax.gov.kh), 84-page scan `law_taxation_2023.pdf`; read with tesseract Khmer
  (tessdata_best `khm`, OCR in `law_taxation_2023_khm_ocr.txt`) and checked on the page images (pp. 20-23):
  - art. 41: residents are taxed on Cambodian- and foreign-source salary.
  - art. 45: monthly base of a resident = taxable salary less (1) "ប្រាក់កាត់ទុកដែលជាកាតព្វកិច្ច" under the labour and
    social-security laws and (2) the exempt payments of art. 44.
  - art. 46(2): a resident employee with dependent children and/or a spouse who is only a homemaker ("សហព័ទ្ធដែល
    ធ្វើតែជាមេផ្ទះ") gets a reduction of the base "តាមចំនួនដែលត្រូវកំណត់ដោយអនុក្រឹត្យ" (amount set by sub-decree).
  - art. 47: progressive rates "០(សូន្យ)ភាគរយ ៥(ប្រាំ)ភាគរយ ១០(ដប់)ភាគរយ ១៥(ដប់ប្រាំ)ភាគរយ និង ២០(ម្ភៃ)ភាគរយ" on the
    monthly taxable salary, withheld by the employer; the bands are set by sub-decree.
  - art. 48: fringe benefits at 20 % of their market value (not in the household contract).
  - art. 49: nonresidents 20% final on taxable Cambodian-source salary, excluding separate fringe benefits.
    Prakas575/2024 arts3(6),5(3),7(2),14(2),24; scope
* Sub-Decree No. 48 ANKr.BK of 11 March 2024 on the monthly taxable salary and annual taxable income bands (GDT
  sub-decree list, status "Valid" on 2026-11-20; 3-page scan, read on the page image p. 2):
  - art. 3(1) monthly bands (riel): 0-1,500,000 0 %; 1,500,001-2,000,000 5 %; 2,000,001-8,500,000 10 %;
    8,500,001-12,500,000 15 %; over 12,500,000 20 %.
  - art. 3(2): reduction of the base "១៥០ ០០០ រៀល ក្នុងកូនម្នាក់ៗក្នុងមួយខែ" (150,000 riel per dependent child per month)
    and 150,000 riel a month for one homemaker spouse; where both spouses work the child reduction goes to one spouse only.
  - art. 4 annual bands (riel) for sole proprietorships: 0-18,000,000 0 %; to 24,000,000 5 %; to 102,000,000 10 %;
    to 150,000,000 15 %; over 150,000,000 20 %.
  - art. 6: in force from the date of signature (11 March 2024), so for the whole of 2025.
Household mapping: each adult's `wages` is a year's taxable salary paid evenly over 12 months (`perPeriod 12`);
`selfEmployment` = the annual taxable income of a sole proprietorship (art. 4). Rounding: whole riel, down (the texts
print no rounding rule). Children in the household are taken as dependent children (the sub-decree does not define them).
-/

namespace KhTax
open TaxKernel

/-- Sub-decree 48/2024 art. 3(1): monthly salary bands (riel). -/
def sched : Schedule := Schedule.ofList [(0, 0), (1500000, 500), (2000000, 1000), (8500000, 1500), (12500000, 2000)]
/-- Sub-decree 48/2024 art. 4: annual bands for a sole proprietorship's taxable income (riel). -/
def schedSP : Schedule := Schedule.ofList [(0, 0), (18000000, 500), (24000000, 1000), (102000000, 1500), (150000000, 2000)]

/-- art. 3(2): 150,000 riel per dependent child and 150,000 for one homemaker spouse, per month. -/
def childRelief : Int := 150000
def spouseRelief : Int := 150000

/-- Tax for one month on a monthly salary `m` with a monthly base reduction `r`. -/
def monthTax (r m : Int) : Int := sched.tax Rule.unitDown (pos (m - r))

/-- A year's salary tax for one employee: 12 months of the monthly tax. -/
def yearTax (r wages : Int) : Int := perPeriod 12 (monthTax r) wages

/- The monthly table is the yearly table / 12: at the top band edge the month's tax is 5 % of 500,000 + 10 % of
   6,500,000 + 15 % of 4,000,000 = 25,000 + 650,000 + 600,000. -/
#guard sched.tax Rule.unitDown 12500000 = 1275000
#guard schedSP.tax Rule.unitDown 150000000 = 300000 + 7800000 + 7200000

/-- SD144 art.4: «៤០០ ០០០(បួនសែន)រៀល» minimum and
«១ ២០០ ០០០(មួយលានពីរសែន)រៀល» ceiling, monthly; twelve equal-pay months.
SD32 arts.8-9 require monthly contributions; no contribution without wage employment. -/
def nssfPensionBase (wages : Int) : Int :=
  if wages > 0 then clamp (12 * 400000) (12 * 1200000) wages else 0

/-- SD32 art.8: «២%(ពីរភាគរយ) ជាបន្ទុកកម្មករនិយោជិត»; the employer has the same share.
Prakas170 cl.2: «ចាប់ពីថ្ងៃទី១ ខែតុលា ឆ្នាំ២០២២»; SD32 art.34 gives five years,
so this rate applies in both 2025 and 2026. Whole-riel downward monthly rounding is a convention. -/
def nssfPensionAmount (wages : Int) : Int :=
  perPeriod 12 (fun m => divR .down (200 * m) BP) (nssfPensionBase wages)

/-- Labour Law coverage (SD32 arts.2-3); Prakas168/2022 art.17 and274/2026 art.13:
«អាយុចាប់ពី៦០(ហុកសិប)ឆ្នាំឡើង» ends mandatory remittance for members aged60orover.
SD32 art.18(2) places continued contributions at60 in the voluntary scheme. -/
def nssfPensionCovered (c : Canon) (i : Nat) : Bool :=
  (c.year == 2025 || c.year == 2026) && (c.adults.getD i {}).age < 60 &&
    boolField ((arrField c.raw "adults").toList.getD i Lean.Json.null) "nssfPensionCovered" true

def employeePension (c : Canon) (i : Nat) (wages : Int) : Int :=
  if nssfPensionCovered c i then nssfPensionAmount wages else 0

/-- Law on Taxation 2023 art.45(1): mandatory social-security withholdings reduce salary income. -/
def salaryAfterPension (c : Canon) (i : Nat) (wages : Int) : Int :=
  pos (wages - employeePension c i wages)

/-- Law on Taxation 2023 art.46(2), Prakas575/2024 art.12(2):
«ផ្អែកលើការបង្ហាញភស្តុតាងនៃស្ថានភាពគ្រួសារ» requires family evidence.
An absent fact preserves the declared-family input convention in both years. -/
def salaryFamilySituationShown (c : Canon) (i : Nat) : Bool :=
  boolField ((arrField c.raw "adults").toList.getD i Lean.Json.null)
    "khFamilySituationShown" true

structure Res where
  tax : Int
  base : Int
  reliefMonthly : Int

/-- Individual taxation; Law46(2) family evidence is required for each claimant.
SD48/2024 art.3(2) assigns the child reduction to only one eligible spouse. -/
def residentWageTax (c : Canon) : Res :=
  let kids : Int := c.nChildren
  let ch := childRelief * kids
  match c.adults with
  | [a] =>
    let w := salaryAfterPension c 0 a.wages
    let r := if salaryFamilySituationShown c 0 then ch else 0
    ⟨yearTax r w, pos (w - 12 * r), r⟩
  | [a, b] =>
    let wa := salaryAfterPension c 0 a.wages
    let wb := salaryAfterPension c 1 b.wages
    let shownA := salaryFamilySituationShown c 0
    let shownB := salaryFamilySituationShown c 1
    let chA := if shownA then ch else 0
    let chB := if shownB then ch else 0
    let spA : Int := if shownA && c.married && b.earnings ≤ 0 then spouseRelief else 0
    let spB : Int := if shownB && c.married && a.earnings ≤ 0 then spouseRelief else 0
    let o1 := yearTax (spA + chA) wa + yearTax spB wb
    let o2 := yearTax spA wa + yearTax (spB + chB) wb
    let useA := o1 < o2 || (o1 == o2 && chA ≥ chB)
    let ra := spA + (if useA then chA else 0)
    let rb := spB + (if useA then 0 else chB)
    ⟨min o1 o2, pos (wa - 12 * ra) + pos (wb - 12 * rb), ra + rb⟩
  | _ =>
    let ws := c.adults.zipIdx.map fun (a, i) => salaryAfterPension c i a.wages
    ⟨sumInts (ws.map (yearTax 0)), sumInts ws, 0⟩

/-- Existing factual residence classification; no inference from nationality. -/
def salaryResident (c : Canon) (i : Nat) : Bool :=
  let a := (arrField c.raw "adults").toList.getD i Lean.Json.null
  -- N1 (30 Nov 2026), tax year 2026 on: the household key `resident` (false = non-resident) is read as `taxResident`
  -- is (Law on Taxation 2023 art. 49; Prakas 575/2024 art. 14(2): 20 % on a non-resident's salary); 2025 unchanged
  boolField a "taxResident" true && !(decide (c.year ≥ 2026) && a.getObjValD "resident" == Lean.Json.bool false)

def hasNonresidentSalary (c : Canon) : Bool :=
  c.adults.zipIdx.any fun (_, i) => !salaryResident c i

def salaryClass (j : Lean.Json) (key : String) : Except String String :=
  match j.getObjVal? key with
  | .error _ => .ok ""
  | .ok .null => .ok ""
  | .ok (.str s) => .ok s
  | _ => .error (key ++ " requires a string classification")

/-- Law2023 art49; Prakas575/2024 art14(2): «អត្រា ២០ (ម្ភៃ) ភាគរយ» (20%).
The ordinary wage contract is Cambodian-source taxable cash salary from a domestic
employer, paid evenly through twelve months, before mandatory contributions.
Explicit source/type/employer/treaty exceptions are handled below. Only exact
whole-month salary and whole-KHR monthly tax are computed in this new branch. -/
def nonresidentSalary (c : Canon) (i : Nat) : Except String (Int × Int) := do
  let wages := (c.adults.getD i {}).wages
  if wages == 0 then return (0, 0)
  if c.year != 2025 && c.year != 2026 then throw "salary rule year is not read"
  if wages < 0 then throw "negative gross salary is outside the input contract"
  let j := (arrField c.raw "adults").toList.getD i Lean.Json.null
  let kind ← salaryClass j "employmentType"
  if kind != "" && kind != "ordinary" then
    throw "technical assistance or special employment exemptions require separate source conditions"
  let source ← salaryClass j "wagesSource"
  if source == "foreign" then return (0, 0)
  if source != "" && source != "domestic" then throw "mixed or unknown employment-source allocation is not computed"
  let treaty ← match j.getObjVal? "salaryTreatyClaimed" with
    | .error _ => pure false
    | .ok .null => pure false
    | .ok (.bool b) => pure b
    | _ => throw "salaryTreatyClaimed requires a boolean fact"
  if treaty then throw "salary treaty exemption conditions are not computed"
  let employer ← salaryClass j "employerCountry"
  if employer != "" && employer != "KH" && employer != "kh" then
    throw "foreign employer requires permanent-establishment/fixed-base and salary-bearing conditions"
  if wages % 60 != 0 then
    throw "fractional monthly salary or tax: nonresident KHR rounding precision has not been established"
  return (wages / 5, wages)

def salaryBase (c : Canon) (i : Nat) : Int :=
  if salaryResident c i then salaryAfterPension c i (c.adults.getD i {}).wages
  else ((nonresidentSalary c i).toOption.getD (0, 0)).2

def employeeSalaryTax (c : Canon) (i : Nat) (relief : Int) : Int :=
  if salaryResident c i then yearTax relief (salaryBase c i)
  else ((nonresidentSalary c i).toOption.getD (0, 0)).1

/-- Optional factual study classification; absence is not a negative answer. -/
def salaryStudyFact (j : Lean.Json) (key : String) : Except String (Option Bool) :=
  match j.getObjVal? key with
  | .error _ => .ok none
  | .ok .null => .ok none
  | .ok (.bool b) => .ok (some b)
  | _ => .error (key ++ " requires a boolean study fact")

/-- Prakas575/2024 art13: «អាយុមិនលើសពី ១៤ឆ្នាំ» (not over14), or
«អាយុមិនលើសពី ២៥ឆ្នាំ កំពុងសិក្សាពេញម៉ោង ... ទទួលស្គាល់ជាផ្លូវការ»
(not over25, full-time study at an officially recognized institution).
Declared children denote supported children of the employee; age/study status
is constant throughout the input year. Birthday and graduation months require
monthly data and are outside this annual input contract. Applied to the new
mixed-residence branch only; the resident-only mapping is unchanged. -/
def mixedSalaryChildren (c : Canon) : Except String Int := do
  if !(c.adults.zipIdx.any fun (a, i) =>
    salaryResident c i && salaryFamilySituationShown c i && a.wages > 0) then return 0
  let mut count : Int := 0
  for (child, i) in c.children.zipIdx do
    if child.age <= 14 then count := count + 1
    else if child.age <= 25 then
      let j := (arrField c.raw "children").toList.getD i Lean.Json.null
      let fullTime ← salaryStudyFact j "fullTimeStudent"
      let recognized ← salaryStudyFact j "recognizedInstitution"
      if fullTime == some false || recognized == some false then pure ()
      else if fullTime == some true && recognized == some true then count := count + 1
      else throw "resident dependent-child relief requires full-time study and recognized-institution facts for ages15-25"
  return count

/-- Law46(2) family reductions require a resident claimant with family evidence;
those reductions cannot reduce a nonresident base. -/
def wageTax (c : Canon) : Res :=
  if !hasNonresidentSalary c then residentWageTax c else
  match c.adults with
  | [_] => ⟨employeeSalaryTax c 0 0, salaryBase c 0, 0⟩
  | [a, b] =>
    let children := mixedSalaryChildren c
    let knownA := !salaryResident c 0 || !salaryFamilySituationShown c 0 || children.isOk
    let knownB := !salaryResident c 1 || !salaryFamilySituationShown c 1 || children.isOk
    let ch : Int := childRelief * children.toOption.getD 0
    let ra : Int := if salaryResident c 0 && salaryFamilySituationShown c 0 && knownA then
      ch + (if c.married && b.earnings ≤ 0 then spouseRelief else 0) else 0
    let rb : Int := if salaryResident c 1 && salaryFamilySituationShown c 1 && knownB then
      ch + (if c.married && a.earnings ≤ 0 then spouseRelief else 0) else 0
    ⟨(if knownA then employeeSalaryTax c 0 ra else 0) +
        (if knownB then employeeSalaryTax c 1 rb else 0),
      (if knownA then pos (salaryBase c 0 - 12 * ra) else 0) +
        (if knownB then pos (salaryBase c 1 - 12 * rb) else 0), ra + rb⟩
  | _ =>
    ⟨sumInts (c.adults.zipIdx.map fun (_, i) => employeeSalaryTax c i 0),
      sumInts (c.adults.zipIdx.map fun (_, i) => salaryBase c i), 0⟩

def nonresidentSalaryUnsupported (c : Canon) : List String :=
  let employee := c.adults.zipIdx.flatMap fun (_, i) =>
    if salaryResident c i then [] else
    match nonresidentSalary c i with
    | .ok _ => []
    | .error why => [s!"nonresident salary (adult {i + 1}) not computed: " ++ why]
  employee ++ (if hasNonresidentSalary c then
    match mixedSalaryChildren c with
    | .ok _ => []
    | .error why => ["nonresident salary household: resident salary component not computed: " ++ why]
    else [])

def out (c : Canon) : Out :=
  let r := wageTax c
  let pension := sumInts (c.adults.zipIdx.map fun (a, i) => employeePension c i a.wages)
  let sp := sumInts (c.adults.map fun a => schedSP.tax Rule.unitDown (pos a.selfEmployment))
  Out.make c "KH" "KHR" r.tax (surtaxes := [("taxOnIncomeSoleProprietorship", sp)])
    (employeeSocial := pension)
    (detail := [Out.d "mandatoryEmployeePension" pension, Out.d "monthlyBaseReduction" r.reliefMonthly, Out.d "annualTaxableSalaryAfterReliefs" r.base,
      Out.dStr "note" (if hasNonresidentSalary c then "Law on Taxation 2023 arts45-49; Prakas575/2024 arts3,5,7,12-14,24: resident salary bands/deductions retained; nonresident ordinary taxable domestic salary 20% gross, no resident-only pension/family deduction; explicit foreign-source ordinary wages excluded; source/employer/treaty/precision exceptions unsupported. Social contributions are computed separately under their existing coverage rules. Other income remains outside this salary-status correction." else "Law on Taxation 2023 arts. 45-47 + Sub-Decree 48 ANKr.BK (11 Mar 2024) arts. 3-4; monthly salary = annual / 12; SD32/2021 art.8 + SD144/2021 art.4 + Prakas170/2022 cl.2: mandatory NSSF employee pension deducted under art.45(1), 2025 and 2026 first stage; ordinary wages are covered Labour Law employment below age60 (Prakas168 art.17 / Prakas274 art.13), adult nssfPensionCovered=false specifies other coverage; self-employment = sole-proprietorship taxable income (art.4 annual bands)")])
    (unsupported := [(if hasNonresidentSalary c then "NSSF pension: coverage is independent of salary-tax residence; public-sector, voluntary, partial-year, foreign-coverage and multiple-employer questions are not determined by this salary correction; existing nssfPensionCovered and age rules remain" else "NSSF pension: public-sector schemes, voluntary contributions and benefits, grandfathered benefit arrangements, birthdays within the year, partial-year employment and multiple-employer allocation are not computed; wages use the covered resident employee scope unless adult nssfPensionCovered=false")] ++
      (if c.interest ≠ 0 ∨ c.dividends ≠ 0 ∨ c.rentalIncome ≠ 0 ∨ c.capitalGains ≠ 0 then
        ["investment income: the withholding-tax and capital-gains provisions of the Law on Taxation 2023 were not modelled"] else []) ++
      (if c.adults.any (fun a => a.pension ≠ 0) then ["pensions: treatment not read"] else []) ++
      nonresidentSalaryUnsupported c)

def country : Country := { code := "KH", name := "Cambodia", currency := "KHR", year := "2025", compute := out }

theorem sched_progressive : sched.progressive = true := by decide
theorem schedSP_progressive : schedSP.progressive = true := by decide

end KhTax
