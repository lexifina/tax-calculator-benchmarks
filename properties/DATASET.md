# Property dataset: what it holds

Licence: CC0 1.0. Model version: the 191 frozen builds in `generator/models.tsv` (frozen 2026-12-04T20:42:06Z).

## Cases

Each case is one household (or company line) evaluated by one jurisdiction's model for 2025 and, separately, for 2026. Cases are grouped in tasks; the task id, the case group and the position in the group make the `case_id`. Tiers:

- **T1** thresholds: every fixed amount in a comparison or a named limit of the model's source (as an annual amount, a monthly amount x 12, or in cents), tested one unit below, at and one unit above, and at 14 steps on each side (step = amount / 2000), for 24 household configurations; plus the amount one unit below / at / above as interest, dividends, rental income and capital gains of a single earner at the reference wage W.
- **T1x** 12 further steps on each side of every threshold, same configurations.
- **T3 / T3x** households in full combination: adult age (22, 35, 45, 60, 67, 75), children (none; 0; 4; 17; 3, 12; 1, 6, 11; 2, 8, 15, 17; 5, 18), single / married with one earner / two earners / equal earners, income mix (wages, self-employment, pension and mixes), income in multiples of W (0, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 1, 1.25, 1.5, 2, 3, 5, 10, 20; T3x: 0.05, 0.15, 0.3, 0.7, 1.1, 1.75, 2.5, 4, 7, 15), in every region the model takes, each region given explicitly; two-earner couples also with the spouses in reverse order.
- **T4 / T4x** every input of the probe list (income by kind, foreign income and tax withheld, disposals by asset kind, company profit) at several amounts on four base households, and record fuzzing (income, disposal, purchase, asset, vehicle and transfer records, household amounts, ages, numbers of children, extreme and deliberately invalid values, company lines). Invalid inputs carry `"valid": false` in `meta`.
- **T5** wage (or pension / self-employment) scans from 0 to 4 W in steps of W/2000 for nine household templates, a single earner on to 30 W, in every region. **T6** finer scans (W/8000, 0 to 2 W) of six family templates.

The run had a fixed time budget: every T1, T1x, T3, T3x, T4 and T4x task ran; 1948 planned T5 / T6 scan tasks did not. The published results are the 5236 tasks in `digests/tasks.parquet`; `run.py --list` lists every planned task.

Regions: the values a model takes were read from its source and kept when a household with the value gets a different result from one without it. A few such values are not regions (the model reacted to the text); their cases are kept and flagged `region_is_real = false`: IS "average"; IT "FR"; IT "XX"; IT "XX.YY.ZZ"; IT "deposit"; IT "deposits"; IT "money lines in euros with cents"; IT "time"; IT "units"; IT "value"; LI "property situs"; SE "convention"; SE "custom municipal rate"; SE "municipal first"; SE "state first"; SE "statute".

## Properties

- `crash`, `timeout`, `non-json`, `no-output`, `error-line`: the model did not answer a valid case with one JSON line;
- `nan`: a non-finite number in the answer;
- `net>gross+benefits`: net income above gross income plus benefits plus refundable credits booked as negative tax;
- `take-home-drop`: in a scan, net income falls from the previous case although the scanned income rose by one step (many such cliffs are what the law sets);
- `spouse-swap`: a two-earner couple pays a different household tax with the spouses in the other order;
- `year-change`: household tax changes by more than 30 % and USD 300 from 2025 to 2026 (T3 and T5 cases);
- `negative-tax`, `absurd-magnitude`: for fuzzed inputs, a negative tax heading the input does not explain, or a result far above every amount on the line.

A violation is a signal to check against the law, not a finding of error. Its cause names the tax heading that moved (for example `drop:1100`: income tax rose at the step; `year:2100+`: employee contributions rose from 2025 to 2026).

## What was kept

- `violations/`: every case of every property except year changes (all of them), and for year changes the 1,000 cases with the most money at stake in each group (ties by case id): 221,459 of 2,732,541 year-change cases. `groups.parquet` gives every group's full count.
- Cases violating each property: negative-tax 6, spouse-swap 50,146, take-home-drop 288,462, year-change 2,732,541.
- `summary/`: every country, region and property, including those with no violation.
- `digests/`: 5236 tasks, 278 partitions, 121,545,749 rows.

## Text in the model answers

The published tables keep the figures, codes, tax names and headings of every answer and the property verdicts. The free-text fields of the answers (legal-basis notes, reasons a tax is not levied, model notes, messages) are not published.

## Model builds

Source: lexifina/lean-tax-models at the commit in `MODEL_SOURCE.md`, plus `generator/model_overrides/`.

| jurisdiction | executable | sha256 |
|---|---|---|
| AD | adglobal | 565d3f4930ce191ebb5e186a6df6d0b9bb487f10452c220cdf5c8412ad337411 |
| AE | aeglobal | 7e7fbea79e35b2e365a2dd6d700a2d96e83688cd23f692118a12158d0d3e28cf |
| AF | afglobal | cc17ca3c160e66ef6c26beb860ba86b3d2cbb6343c80d0b75765dcaf53bda7cf |
| AG | agglobal | 65d8b2e8afcfd6dba1ee0de74ba19ad22d442bf50bd6c4b6a451731f27e082ef |
| AL | alglobal | 12628bc68cc9950dc21b0b736e802f2810829558770526e0265b786ecbf3ec0b |
| AM | amglobal | da867060e16d221e978a5bdcf333a959e9eaf1a2d04abb26cbb9b34ed9790b86 |
| AO | aoglobal | 869c44d6e713e286cece52c59a0e8f0ad449e913bf4e87299dde1e7a2f7c0911 |
| AR | arglobal | a7108b6fccc077869c899fce9f3a5c9c1472343361d4fa786f3ebcd50bdaee47 |
| AT | atglobal | b4d9a70577e852e4fdb95b67e5c18c90f15296d14cf46eb17d1300dea91f5328 |
| AU | auglobal | d13ee43e5ed2bd641b292ee4546db7cec807dc80e77e3fe286bf40e5f7581c95 |
| AZ | azglobal | f61d4bd616dfe926fd1a6fd5c097c54a7f3eadd957fc49b9a13708e79fe62a3d |
| BA | baglobal | 2b90adeb61f5ed3d5a9075ea59b85b416e72946f4fdaf40a0c493cf4a0d8944c |
| BB | bbglobal | f7ba6f91139025accd3af81032057e613f50a94d18ac99bc13212573c8b948ff |
| BD | bdglobal | b1f30b23f985a1a2b312aa304213ea248fb822c1dad939b858b7543d3aa9c45c |
| BE | beglobal | f0705e344abcf1d889fe4ac3873f480e46cc46cc1e7399b96c387cab411b09d2 |
| BF | bfglobal | 787b5906b27c61860ace702fcd4ee107f6227e98d87f5ec802d6214eefcdae72 |
| BG | bgglobal | c3a99b7455cf86c951be3169796b2f99e4f384f0139ecd72b0aa06c5b9d14aeb |
| BH | bhglobal | 831d613f00a6b7f768f738584e9eabf3d9eb4c84057b0d7f0abaaab510ae2e14 |
| BI | biglobal | 62d26453e738104a8c0a669a55c46f4ec05fde12e5ede88715e2c841220623d9 |
| BJ | bjglobal | 2e7412aef50f7d8f7fa579d5698b65329ddc6bbe4ddc4821cde0c6cfe240a73c |
| BO | boglobal | 74179ea02657b87593949a2919abe9bf61dc418936e15235ba4cbdb3f7235a23 |
| BR | brglobal | 8d31c94faa46bba9f1dbd9c5d95ab562dad1355addea8e4c904fbab37190bf85 |
| BS | bsglobal | b96419e3a85bb3516be48f643089902b69e187c29d133d84bd6a322c44578527 |
| BT | btglobal | 446b83b8dc2b8675532fe7413e6b8761e61e9db91d5304235b531e73826e4db5 |
| BW | bwglobal | 1c6ab82019e6308b4508e9698f21b65fd379d91f2117facb2a3e9538d8e90ec7 |
| BY | byglobal | af4cfe9ea6dc8deb4f21b4eed5ee6bf069956381ae1401c3c89c6a02300aefe2 |
| CA | caglobal | 680fb1d29c951ca2083b0a48ff10a973716b7b9006b13e9e62f8fc2389ab0eda |
| CD | cdglobal | 454d908effcc9e55a17b80ffc6c3fd8b89f36b8e774edd62e34d7d3e264a9f63 |
| CF | cfglobal | bdc8a11e49fde219bc048f3d42af262890d8b8ccadda1ca79111109bd188ee13 |
| CG | cgglobal | 1e1f7f486648f586808f9d3e852a8c7ef3e70e14d9a7476544d30cbc3ec9970e |
| CH | chglobal | 42a1346c2168233c717458c2d9b6d0b499a2b8221227dd5cd5d9f533b86b0441 |
| CI | ciglobal | 143f1486232a70125a8013811664af7be8191580bf1c714f3519446719266261 |
| CL | clglobal | 15000e769330167e95e2b324a2aadead94f8c670ce6307081610a9a3ba919503 |
| CM | cmglobal | 32884e92fed6566e222069867d482ae6cd6f736d65f40de4dffdc08148bc8145 |
| CN-MO | cnmoglobal | 5e294f313773f07204d96ddfabb41aa5e810de759fd7d25403816b24bfe72f18 |
| CN | cnglobal | 3bc93dbb6364b58d685f0ae1afaaa056f7c5b1ccca54c4662e010a263044f8e0 |
| CO | coglobal | c76b8fbe555b2daad9a77e351d6025949de742243210b91e4036cde7269fcbab |
| CR | crglobal | 99cff02f2f7a25b574e62f1d805f582bb4a7f313198d7c1ef2544c96dade0d2e |
| CU | cuglobal | 2071e34a5c4a11eaf84052c4556732e3781ba6e1b8e785ffc4881aa19b726f5f |
| CV | cvglobal | de6af31bc96e82a4d832c415c41632b2e852cf4ce602cd30e0c9eeb72a7670b0 |
| CY | cyglobal | 1a616f9ee7c6efba9878bd0d254832d833467d36e6ba20c17571ba793c0aba3a |
| CZ | czglobal | 2f364b3c7c85b3c8b1b9b07bd08d79ca658707f65546b94fbc5c9f3a4c20fd5e |
| DE | deglobal | a2c34ebf9760fafbd25316482b7388a26ad23457f1cf1198ba5fc88d4cb3a827 |
| DJ | djglobal | d2df4d1cf18017f5dab83069332d830e468126c4ba280e512bb29cb4be08e5ec |
| DK | dkglobal | 9c233bc19d4c6711cdccea3dc790232d03bcbf18fbdf04ff559d6ddb60b64a42 |
| DM | dmglobal | bcf686ff1dd0239a3d62eb60877efac773a85a15b890d56f52590bdd09730c79 |
| DO | doglobal | e6b0f16a2b0b35a02fc9b6796c92f74edcfd4d14fad0211ed2e3d78a68f302b1 |
| DZ | dzglobal | 30aff11f3c6007c21ce2f8e9082cbd61ca7eae6a389e590b8617b6459e02a828 |
| EC | ecglobal | 8afe7eabdee0d0a7a6708d0a30b7b376bc01b55a6f18ef1880fcb9b4695c8666 |
| EE | eeglobal | 0712551d7da6812bd942b98683af5c833a9949c390d009d87b6f99406c38d372 |
| EG | egglobal | 2b25a9d9c10eedb49589489c90a98471c937ea0cc5c1f4ebdce6b06818c16e52 |
| ES | esglobal | 590870e0ed1780772477c4a46acd203bbb535e26bd5161b3a58dcf6b0a251332 |
| ET | etglobal | 7ad0d6ee502dba3cc40b2774aff80bf37958f575e3f09da038782eace8a3ac6a |
| FI | figlobal | 55275882b7953bd1937184d3f7b060f7260979e49b6a171f5b0ff700fd676fe0 |
| FJ | fjglobal | 18ce79367013643fdaa2b98644eb7352aede6c9747404961fe0a152ba759433f |
| FM | fmglobal | 3eb3be0a8041edab83562495898ab77dfeab92900f22e7764ccd9fb340d021ec |
| FR | frglobal | 43b615e5684bd6255e114ef98adf986aab546f7fcdc0d588ec739405e68e1e5b |
| GA | gaglobal | 6e045050e590d6b98871a0a6497e3d1e72e268164c1dcc10ceda19c8f1bc1050 |
| GD | gdglobal | ea35c3ca6d0af1ad15f82f636c5f014ee1d96ff20c51e08a3ea680fd210ba4d8 |
| GE | geglobal | 74a67d9c1c00bae624a80087e304d087ddf12dc8f0fd8da3fb8c5af15e51c733 |
| GG | ggglobal | 9fdcbc261c6a061f97f10d8e2ed70ee2f2262ab8cb47887e57280d799e8a2019 |
| GH | ghglobal | 5d0751ef102146aab64e186089b65f9eeda9b270ff1b2d75150ecbeb23351cf0 |
| GN | gnglobal | 9b648eab0a2d3f07bbb01b3c8c3a3d8f4916998ffb44327d7004254fd516a859 |
| GQ | gqglobal | ecd916a27c80cf8aca860d5b15e0498ee57fcd8ea8dbed99da94388d8135b01c |
| GR | grglobal | 7be461950b0ead835cf1b2262b5c4a3cb310148f6c4f3998f2481161e80c8a2d |
| GT | gtglobal | 0fdca8dcc819ac612d4ee6d0c68e35a5469bdae5611c425e38280a283b81cb23 |
| GW | gwglobal | 04c3c68b3b42ffeb35ab6c969159673a5ad5f75c64202d9778c06240b2e28193 |
| GY | gyglobal | c167f0e689e55a33c0c880a1c2366c0a0127c4edf78b8c63462b00f4c81acd3c |
| HK | cnhkglobal | bffc9d0625cca233f284d3e3c1723a3a37fae9e446ad2c1ebf8b5110c20d80c0 |
| HN | hnglobal | 751d5dafc0e5fc954b5fea523887ec1717743fb8df86d844602a4f6bd0dc3583 |
| HR | hrglobal | 78e86ca3f13997bcf5f08896076eb44e1aaa314e355edd97adc64bc8849b5d72 |
| HT | htglobal | 1f6d360cebee6d7c9e5eac8427193e74e9334e04f28414d2522105ce040feed3 |
| HU | huglobal | c779ba8d5899b7b24defa31d6a5a0cdb0bee6d24bcf37688dbde53464a8864c7 |
| ID | idglobal | 0356a539401a70c90b5e136e2eb38f13f3a253451fbd1c52c1c398276cafde68 |
| IE | ieglobal | 59184b10f4a259158ced8e0722a7bf07c0c9c84b6e65f89ebe714f4a5f8fda01 |
| IL | ilglobal | 3d36033a4af5eae1ada8e223ef11e560009bb7b5c4da99b308f4d7955b0263be |
| IN | inglobal | 6d3b4714995a594bd1318dc8321bf0a3bd946b6d1c2427bf95af59f6ccfa28fc |
| IQ | iqglobal | e7b2a4695feca4a58da4b4cc87fb029f305cc42ee8dc924ec82585ee8a7582b3 |
| IR | irglobal | 26259b1cdf8262a21a4b336a008ff29a88275422561607ee3718cad94a36429a |
| IS | isglobal | 79d2c86b455882de5bf529ed684da7223f6cc99dff2f2b5154ce8f927295d07d |
| IT | itglobal | f3ef390be7bd2afed03bc8c5dca8e9e861a196a754f335a4dd450400e1ea67f2 |
| JE | jeglobal | 4639fb100437b80f2d1a10fb9d91d0b2a1ca16a0e99350f310417e61a23d4a34 |
| JM | jmglobal | 0edb3d9000ce2ddae2fa1b26f37b242e2a0e2dc8a7c58dc83efedea8c6c7c4d2 |
| JO | joglobal | 195eaeb19dcd138849f0266b5975a5f4237ddaa3b2b18f0c32d9b7eb8a6d689e |
| JP | jpglobal | 9c754da35feac3d6367fc1f61baf51306eae783d3ec419cba2ebb7d9e1471263 |
| KE | keglobal | c2f5718755f14a8dc1b7d996d2eeb3c9030ba1a188171cefcc0c5195e1e67466 |
| KG | kgglobal | 3d5b6bda083f3129c6e79132235ea1a0cf40d171c0940b9ffbb617c98433b8a9 |
| KH | khglobal | a86860c5ac18aa732f6a9587ccd6371ef69dc027dba94268be5f50ec185e261d |
| KI | kiglobal | 3f95babd774f7262c0bc0ed73755563ee9330ed30cb80f939c68ab3fa6f8cbc8 |
| KM | kmglobal | 072021be685e1b1e7799cf6f9d192d269802bc2149793d3d813f3e00fde7cde1 |
| KN | knglobal | e79591f691df593761924013fe2b89f1e1455cad91503661f93beaad66d52f53 |
| KR | krglobal | 158bf9608696b7ba30e53035fff5eb1b7e47494ae48f5fbaad93535a1cc3a7fb |
| KW | kwglobal | 2da25644d66b63a8377a5227b2ca1afb8f5db1b9e1d3e536653c19952c6d9404 |
| KZ | kzglobal | 9498ff5140bbb696b60475bb9c2842c3a17d98fdb60242ec2d2e5025e43eb988 |
| LA | laglobal | 4c4ed13102538eb38efccedb977348c8fb062c9c8eabf1a1a7ba4352b04ef2b9 |
| LB | lbglobal | 7a13368b70adb61f2f5272523606ee9aaf5e8fb207dc147eaf6f86c693ab20e4 |
| LC | lcglobal | 25ed2fec1ca8a315c68adced3e4dfa25ad408f5cf6984542300de3c54c63514d |
| LI | liglobal | 554e217aba0116a81f41f59b063a62c5796570d0b548d954eaa36553458c36dd |
| LK | lkglobal | bbc4ad72a9095966bed0d15e735f9c088ded5a64ac507276e9af29289cf98dbe |
| LR | lrglobal | e0d76b675cbc7a50107654cb3c4665d69940a178eb945c666ab48a97fef55660 |
| LS | lsglobal | ce9fdc452ed5445eabdcab03a7298d346d8ca66013217d8711ee1e3cc4b5f7b0 |
| LT | ltglobal | 0d4431a375fab0a59c2e3cd4567575a2a35759bbbb811b1adaac196f88e9bb62 |
| LU | luglobal | aa16ee86317acde3eafe9af2064ab76af666b692de8c549e679ed6d5b7f163fe |
| LV | lvglobal | 2a1c95f12333b20f08c8f73b92eee607c3e5d54ae55e9fa8840f94f7d2575a6b |
| LY | lyglobal | cab2e62ef1db9ff63f8943118d074012d43739b577e365306ee607991aca8414 |
| MA | maglobal | 0dc4229d1c4727d77c75a81eccc40d54d1289a2c437e99f176bcd016241d5868 |
| MC | mcglobal | 6d4f93cb1db283aa2882a903909abe33ed0d5e8305d4f7b69e057e72e05dc50d |
| MD | mdglobal | e661750b931e8e274648317ceaaae3e5a5a7bf2bc3468a92c8cceaf963ecbe17 |
| ME | meglobal | bba02902c27f69608529de7dc79ad31ebd0506199abe773d427736f0479c477a |
| MG | mgglobal | a1db7de3b777f04e2a7b77d95822a12f628a3a250667c33866d3c75a15828176 |
| MH | mhglobal | db4884dd0cc436cb092f31cc85a261a331fc6f6aa9f5cadd7e5f836a4b47b65f |
| MK | mkglobal | 2806d6a3bbaa29dc44c75fefc375330d6443ce4f750d38edf54e517dd1051808 |
| ML | mlglobal | aebdb8bd1d1f9e5864b80977d69d963e8e4a562fb5e1b445ce958bb0531b4508 |
| MM | mmglobal | 087aafc6452441388f2ac9c01623722a33197aa071916e35c8c4a7a4228310d9 |
| MN | mnglobal | c9f02071edc665ee696c554f801db8a234b56560c8afd78b1d332c651fc0e772 |
| MR | mrglobal | cd90af6328f8c6fae48e9fc8f1dd896b14e47a0a58a0c0a282fca19352a69974 |
| MT | mtglobal | 774c387b80ebbc188629ba0bec3c18095b0c42505fe7626d4cc413028cc799c5 |
| MU | muglobal | 2a2ac107f624090c6dea0ec4ac7e492910c867f0cd455b81aead2b57c927804f |
| MV | mvglobal | cd73449b7efe7a6fc9b4f210af971547fa126d85875d197756e850d3afb653ab |
| MW | mwglobal | 17bf7a5ba484c6fee562a288742cb9c2b6b009fcb3e4d1d4191b76f2e4790e10 |
| MX | mxglobal | 945a34ed42bd18f242898dcbb919ea321d1afdff8975d193dfe473a2ab334586 |
| MY | myglobal | dc07eaeb2037dc6d3622188533ff7f530f265fe6896ae973f3e890e3b0c2a85c |
| MZ | mzglobal | 217fa0c7601442ea45e0abf282b7b7b688321e7b002a874a9fd0c2d89c5c309e |
| NA | naglobal | 2d8d6c4e2978f2f37cb43bc9c1f256bfe42f6c61c92ccc6171659c068286837c |
| NE | neglobal | 19c1f68e5703bbaaf4de9392299e629786d5137f5009be449529fbe188c12d55 |
| NG | ngglobal | 2994f8c996d79f770923092301f376be2a7913ce893c7318af1642c9aa40b36c |
| NI | niglobal | 744717a6a7e51355612d0acb2aa7d7a9f9953ff5fd5b3a76f479079aa5cd63a2 |
| NL | nlglobal | 7086ae039c2dcdd8dc89c99f6deae65e2abee4e6da9b8e892c441c70a6aa4250 |
| NO | noglobal | 0202122dd693fc44748ef711ab36abae5fe238b51bad18a5ae73249542938e14 |
| NP | npglobal | 2ceb4aed0b735d7db55ca45a8e52038903d52af62af2168cd90439398293dd4f |
| NR | nrglobal | 4fa2e075376b832f4bfccdeff954790e1a8c63cf28c4311336ea9c92ee76fa23 |
| NZ | nzglobal | a37cf95c2a1f4bed10315d005e5c5e3a9271d9afa8d99c1b263ff682d444e653 |
| OM | omglobal | e59d2443b291784edf063a48d13c17dbebededab8cf8ec5d624a9f45223dd3ee |
| PA | paglobal | 86ce3d2ef815181319a46e3376bc4dc66408501bd49e1dca25aa9711c12d475c |
| PE | peglobal | cc250559f54a0877301f2528bfbc623748037ad98b087196272d0c654b721073 |
| PG | pgglobal | c71a473d9579ba5634321534d11c55aea464fe2a8c8ecda383fb9c3b91bb01ff |
| PH | phglobal | 0dacb36fcdab1b49641c9c82e68dcf0e451f14ea9c910e7cab6fb590dfec0082 |
| PK | pkglobal | b1abe51da4ec6e7aae735d2eb3ac067c0183795e85b410bf4920fade5de6a9b9 |
| PL | plglobal | 362710e00c54010260dcdf1f8ed4fed2c62164e7627e16b7a469d051a74f94a3 |
| PS | psglobal | 8a0c1e10cb5226a44aab9d70e05d21cfb3689ba7b13d7cc2ae71e45847ef6d33 |
| PT | ptglobal | d5d9a4bce97df477f1345f4a619144721711bf640f56ec4b70728709fec33cc9 |
| PW | pwglobal | 94dbbd996fdfb19d86fe1b67e717f2b807475086371bf20bf4c79e0136bb4e96 |
| PY | pyglobal | 924fa383cd727018f3f82c46ae7b02648c8b2d034f7dd9fef75c5cc801133364 |
| QA | qaglobal | b37a2deee393fddd9492ba04ae764dda3e281536841cdb0bf0085093b35424c5 |
| RO | roglobal | d4d686980518e12f50fca833607c10000402e2ac1c5b3dd463e55e1e88ddcc9a |
| RS | rsglobal | ebb2592ad32cad01309ebcc6b8021c09e34e341a7cb44f718efa3715a9f12752 |
| RU | ruglobal | 55f1f087672abc697a29d2488a24fb82308f802c759a0227d1f877e256a1ecd0 |
| RW | rwglobal | 9acca01cfef502998ac0571de35a1f137dbef844cfe773a05163acecd19990a6 |
| SA | saglobal | 3cedd65cd21702f8a972b02b71edb19786dad6667c31442401915b6e748195ea |
| SB | sbglobal | 311a3e5639fa2590bf5700a088e0fa32930d6458357070eea0d34cd3ee30ecec |
| SD | sdglobal | a3388a51b3b63ad276a596dc3310b29b0ed6d86c860b02734149f492c0408e8c |
| SE | seglobal | f5ee34e48a9cb266571b5ceb26e3b3141b5d4fa167d5c5a9cd8dbd2787822d16 |
| SG | sgglobal | a4f4ab4f42d4605a0f619f689d802ed0aee7eaef43243f1abaf1ef63ea2c5780 |
| SI | siglobal | 3404c3c9ee33d37a0422dd5a8b6c1ee2e117b3aac16cb4035c1e4523b4717e8e |
| SK | skglobal | 88195517ef712936df8d7c0a74e73f2d3bae9833b531540853ed85b241d3e139 |
| SL | slglobal | 440aabe9272cd34441aa31faae4707f4787ccfc642ee21942b4094decfdcce45 |
| SM | smglobal | 8aac93abcaeb5b42592de70897304d73392964f1b5319607c6e4962cf798839e |
| SN | snglobal | d8de1b2709f4480531b3ef22dc4534bad1e8f0273a6b0b2fc31cbb8ea7977077 |
| SO | soglobal | 69aac9529931e5f1a07365818399b5a6a04f7374c255740d3dd4ad65e4c26410 |
| SR | srglobal | d9f32f0053c79133c35c83571cd54dfcca346df78ba226f03a3f7a1b1604aadb |
| SS | ssglobal | 894fdfd82a76fcb48c7b5b0e38e7d32c1a0816980b739a0d2742a719bea4f998 |
| SV | svglobal | b653244603e57656edfb008869065de9508018ce0b68875f37fb1e868c5c5498 |
| SY | syglobal | 0efc1ce2d5da19002d0fd038d33b726dc042fd7335b4191beb8bcff0c9d6995a |
| SZ | szglobal | 48fe176abada346ef06706d38f1bf927f910868a88f48e48d359389d1ceda05d |
| TD | tdglobal | 28e00426b2163d9156160896ba6612ed882ffb19215dbb2b3115fa77fa622d65 |
| TG | tgglobal | 2c547d6c85148334a2c3835e21a537f0ab541c72c676d9eb7ae555bbc196c320 |
| TH | thglobal | 5f3ac6e14f1640725ec4957ae09fb1acdb481846dc44bdf84d685dd6cf2d659c |
| TJ | tjglobal | 038020aa5316581850a43d71c87ecb8d33e641866bd574fb5073c6571d33f3ae |
| TL | tlglobal | 4b0af9aed211110ebf38608639311596c6d2e9664975127c9997c41c86a53b67 |
| TM | tmglobal | 97839ecb68909547446dae0267ef9a44822300df18d8ce7053125cac130a4be0 |
| TN | tnglobal | e22ebc9b45f3187ce9f59f384e8c94c81f1de05f206ced924939198ed433c297 |
| TO | toglobal | c20d80c90b6c9102f401a3dbd018357e89b37211fb97d654139fd310390525d1 |
| TR | trglobal | 49e8bb719bb7b3e3b5615aa7c014fa485d346c43e73e17ba7f9b4859e69f821d |
| TT | ttglobal | 149f27026e766009e47ef588b667d92d7e1a04244f833b61a766434fa313378d |
| TV | tvglobal | 23197f575111350bc83a661304ce3a1f611d9794e5632a4057eb198e0ca5562e |
| TW | twglobal | d0997b1736579510063cb6982685272b83cf485413f6ce319517a800756615d4 |
| TZ | tzglobal | f8932412c417dabbe0f9e30f03d838d30a305a09190c909817566ac08b520b0e |
| UA | uaglobal | 5874e5a60e9533eccb43591941a44db21430e390385ea18ce6818dc2ea41d351 |
| UG | ugglobal | 85b0bf9ad8d401fb7a8b52d59f73f8bcd0e1a0c0d88f6fb8e567e472915220d4 |
| UK | ukglobal | 8138fb10d028f0b353e4351726c6e1572e79c1ccfcbbb7cf0a0ea9449a56299d |
| US | usglobal | 0010ec63df871af2e1291da5e1188d93a3ec26cc8875acecdd90eecd63b56630 |
| UY | uyglobal | 984ca9e8ff9f5b15a920db44170cf36233e7272ae18482f49dac8d969756ce47 |
| UZ | uzglobal | 04f54973653d3a7d6f27873b7f213f236f78807a0296e623a1f95e5c9c401701 |
| VC | vcglobal | b6b6be4e29a5dbb0749cc0dc2185acf6ccce643bdd46e5d69f85288e00fd44ff |
| VE | veglobal | 26397caa2197f1d9cecc424c4a684cb8e1f99eda6677fb366a59e8b51eb88751 |
| VN | vnglobal | 16d14e0a1c48ce4d1bbc2a989bc82c7d7b7d24f7716d4669b79b5e2509055fb0 |
| WS | wsglobal | 5486afdd111bcbaa00749077de54d5bfade410ef4e66ab5fa81719c9182526e5 |
| XK | xkglobal | ed8493674590fe75572d3c74cd4c47e000846b55651dccc96644f01c7ad7ffb9 |
| ZA | zaglobal | e9238ea5188535562c5f236240a6e0b637cf5e4b523c304ae7c2ab2d368c9dab |
| ZM | zmglobal | 3742cf812f7168ee9d6c2ad9ffdde1a5acc8c2585f2a86a2304bba0cfa4fbc27 |
| ZW | zwglobal | 9eb9abf830478012b42e81f246e344bcf9b22ad500b3c1eb6e74aa9cfe6af437 |

## Known limitations of the frozen models

1141 open issues were recorded when the models were frozen (reported, not all verified). Open issues per jurisdiction:

AD 2, AE 4, AL 19, AR 7, AT 41, AU 7, AW 1, BA 8, BD 9, BE 14, BG 3, BM 1, BO 3, BR 4, BW 4, BY 2, CA 15, CF 1, CG 91, CH 6, CL 10, CM 2, CN 5, CO 4, CR 4, CU 31, CV 5, CY 5, CZ 6, DE 12, DJ 102, DK 5, DM 7, DO 3, DZ 3, EC 3, EE 4, EG 3, ES 10, ET 25, FI 4, FJ 3, FR 12, GD 2, GH 3, GI 1, GR 4, GW 1, GY 1, HR 18, HU 5, ID 8, IE 10, IL 80, IN 19, IQ 1, IR 11, IS 6, IT 3, JO 3, JP 5, KH 3, KM 1, KR 6, KZ 6, LA 1, LI 6, LK 3, LT 3, LU 8, LV 1, MA 3, MC 1, MG 6, ML 1, MN 2, MR 1, MT 4, MV 1, MX 9, MY 1, NA 1, NE 1, NI 1, NL 17, NO 10, NP 1, NZ 18, OM 1, PA 4, PE 4, PG 10, PH 2, PK 7, PL 7, PT 3, PY 2, RO 3, RS 6, RU 1, RW 1, SA 1, SE 14, SG 6, SI 4, SK 2, SR 9, SS 1, SV 1, TC 1, TD 2, TG 1, TH 3, TJ 2, TM 1, TN 1, TR 22, TT 1, TW 2, TZ 4, UA 2, UK 3, US 164, UY 10, UZ 2, VC 4, VN 3, XK 2, ZA 12, ZM 2, ZW 1.

Check any result of a jurisdiction with open issues against the law, as for any violation.
