import LvGlobal.Pit
import TaxKernel.Global2

/-!
# LV 2025: Property family not reached (incomplete)

* 4100 Recurrent property tax (Likums Par nekustamā īpašuma nodokli (Rīga)): tried not read; would unlock: the act and the reference municipality's 2025 rate (registry choice)


## 4400 Valsts nodeva (zemesgrāmata)
Cabinet Regulation No. 1250, points 5.1, 5.2, 8.1 and 8.6; Cadastre Act transitional point 43¹(1).
The ordinary purchase uses the higher of the deal and the fiscal cadastral valuation, with the fee capped per property.


## 4100 Nekustamā īpašuma nodoklis (rate as input) (incomplete)
Source: Likums Par nekustamā īpašuma nodokli 3. pants (0,2-3 % of the cadastral value; default housing rates by value band where the municipality decides none).
* rate as input: localRates.propertyTax {rate, source, date, municipality}; no rate given: incomplete note per item


## 4100 Nekustamā īpašuma nodoklis (local-tax framework pass, framework (local rate input))
Source: EC Taxes in Europe Database (TEDB), tax 4542, situation 01/01/2025 (rest-api/tax/rate and legalBase, harvested 2026-11-21).
* rate: 'The immovable property tax rate or rates from 0.2 to 3 per cent from the cadastral value ... shall be determined by a local government in the binding regulations thereof ... published ... until 1 November of the pre-taxation year'
* fallback where no regulations are published: 1,5 %; housing 0,2 % to 56 915 EUR, 0,4 % to 106 715 EUR, 0,6 % above (not modelled: Riga publishes its own)
* worked case: home with cadastral value 100 000 EUR, example rate 0,2 %: 200 EUR
-/

namespace LvGlobal.Property
open TaxKernel TaxKernel.Global

def registrationStatute : String := "MK noteikumi Nr. 1250, 5.1., 5.2., 8.1. un 8.6. apakšpunkts; Kadastra likuma pārejas noteikumu 43¹. punkta 1. apakšpunkts"

def p6nod (buyer : EntityKind) : TransferDuty :=
  { name := "Valsts nodeva (zemesgrāmata)", sched := Schedule.flat (if buyer == .company then 200 else 150),
    higherOfAssessed := true, kinds := [.home, .realEstate, .land] }

def p6nodCap (duty : TransferDuty) (p : Purchase) : Int := min 50000 (duty.amount p)

def p6nodCharges (g : CanonGlobal) : List Charge :=
  let duty := p6nod g.entity
  (g.purchases.zipIdx.filter fun (p, _) => duty.kinds.contains p.kind).map fun (p, i) =>
    charge .transactions duty.name (duty.base p) id (fun _ => p6nodCap duty p)
      (event := s!"purchase {i + 1}") (statute := registrationStatute)

def registrationNotes (g : CanonGlobal) : List String :=
  let purchases := g.purchases.filter fun p => (p6nod g.entity).kinds.contains p.kind
  (if purchases.isEmpty then [] else
    ["4400 ordinary Land Register purchase: fiscal cadastral valuation in assessed; family and assisted purchases, exemptions, late filing and mortgage fees not modelled"])
  ++ (if purchases.any (fun p => p.assessed < 0) then
    ["4400 fiscal cadastral valuation absent for at least one purchase; fee on the price alone is a lower bound for the ordinary purchase"] else [])


/-- A case entity from its JSON (local-tax framework pass guards). -/
def lfwG (s : String) : CanonGlobal :=
  match Lean.Json.parse s with
  | .ok j => match parseGlobal j with | .ok g => g | .error _ => default
  | .error _ => default

/-- Nekustamā īpašuma nodoklis (kernel 2.8.0 `LocalTax`, local-tax framework pass). -/
def lfw4100P0 : LocalTax :=
  { key := "propertyTax",   name := "Nekustamā īpašuma nodoklis",   base := .assets [.home, .realEstate, .land],   unit := .percent,   minNum := 2,   minDen := 10,   maxNum := 3,   maxDen := 1,   statute := "Likums \"Par nekustamā īpašuma nodokli\" 3. pants (0,2-3 % of the cadastral value)" }

def missingFiscalAssessment (asset : Asset) : Bool :=
  asset.kind.isRealEstate && asset.assessed < 0

private def territorialHoldings (g : CanonGlobal) : CanonGlobal :=
  let assets := g.assets.zipIdx.map fun (asset, index) =>
    match (assetJson g index).getObjVal? "foreign" with
    | .ok (.bool true) => { asset with kind := .other }
    | _ => asset
  { g with assets }

def recurrentCharges (g : CanonGlobal) : List Charge :=
  let g := territorialHoldings g
  let assets := g.assets.map fun asset =>
    if missingFiscalAssessment asset then { asset with kind := .other } else asset
  lfw4100P0.charges { g with assets }

def assessmentNotes (g : CanonGlobal) : List String :=
  g.assets.zipIdx.filterMap fun (asset, index) =>
    if missingFiscalAssessment asset then
      some s!"4100 Nekustamā īpašuma nodoklis: asset {index + 1}: fiscal cadastral assessment not provided; no amount calculated"
    else none

set_option linter.unusedVariables false in
def families : List Family :=
  [{ name := "4400 Valsts nodeva (zemesgrāmata)", covers := [.transactions],
     run := fun args g prev =>
       p6nodCharges g },
   { name := "4100 Nekustamā īpašuma nodoklis (local rate input, framework pass)", covers := [.propertyRecurrent],
     run := fun args g prev =>
       recurrentCharges g }]

def absent : List Absent :=
  []

def notes : List String := ["LV 4400 Valsts nodeva (zemesgrāmata): PwC WWTS Corporate - Other taxes, 2025-08-29 (archived copy)", "LV 4100 local-tax framework pass: Nekustamā īpašuma nodoklis (framework (local rate input), B)"]

set_option linter.unusedVariables false in
def unsupported (args : List String) (g : CanonGlobal) : List String :=
  let holdings := territorialHoldings g
  registrationNotes g ++ lfw4100P0.unknown holdings ++ assessmentNotes holdings

#guard p6nodCap (p6nod .household) { kind := .home, price := 200000 } == 3000
#guard p6nodCap (p6nod .company) { kind := .home, price := 200000, assessed := 250000 } == 5000
#guard p6nodCap (p6nod .household) { kind := .home, price := 10000000000000 } == 50000
#guard p6nodCap (p6nod .household) { kind := .vehicle, price := 100000 } == 0
#guard ((lfw4100P0.charges (lfwG "{\"id\":\"h\",\"schema\":\"global/2.0\",\"household\":{\"id\":\"h\",\"adults\":[{\"age\":40}]},\"assets\":[{\"kind\":\"home\",\"value\":120000,\"assessed\":100000}],\"localRates\":{\"propertyTax\":{\"rate\":0.2,\"source\":\"worked case (example rate, not a decision)\",\"date\":\"2025-01-01\",\"municipality\":\"(case input)\"}}}")).map (·.due)) == [200]
#guard (lfw4100P0.charges (lfwG "{\"id\":\"h\",\"schema\":\"global/2.0\",\"household\":{\"id\":\"h\",\"adults\":[{\"age\":40}]},\"assets\":[{\"kind\":\"home\",\"value\":120000,\"assessed\":100000}],\"localRates\":{\"propertyTax\":{\"rate\":3.5,\"source\":\"worked case (example rate, not a decision)\",\"date\":\"2025-01-01\",\"municipality\":\"(case input)\"}}}")).isEmpty && (lfw4100P0.unknown (lfwG "{\"id\":\"h\",\"schema\":\"global/2.0\",\"household\":{\"id\":\"h\",\"adults\":[{\"age\":40}]},\"assets\":[{\"kind\":\"home\",\"value\":120000,\"assessed\":100000}],\"localRates\":{\"propertyTax\":{\"rate\":3.5,\"source\":\"worked case (example rate, not a decision)\",\"date\":\"2025-01-01\",\"municipality\":\"(case input)\"}}}")).length == 1
#guard (lfw4100P0.charges (lfwG "{\"id\":\"h\",\"schema\":\"global/2.0\",\"household\":{\"id\":\"h\",\"adults\":[{\"age\":40}]},\"assets\":[{\"kind\":\"home\",\"value\":120000,\"assessed\":100000}]}")).isEmpty

end LvGlobal.Property
