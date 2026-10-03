# REVE setup notes

Gathered 2026-10-03, before any REVE code is written. Nothing was installed, nothing in
`src/` was changed, and neither `model.safetensors` was downloaded. Statements marked
**[unverified]** or **[ambiguous]** are exactly that.

## 1. HuggingFace authentication and access

- **CLI.** `huggingface-cli` is not on PATH. The project venv has `huggingface_hub`
  2.1.1, which ships the newer `hf` command (`.venv\Scripts\hf.exe`) and no
  `huggingface-cli`. The equivalent of `huggingface-cli whoami` is `hf auth whoami`.
- **Identity:** `hf auth whoami` → `user=Kevinbijish`. The token is stored at
  `C:\Users\kevin\.cache\huggingface\token`; it was not printed.
- **Access: granted for both repos.** All small files listed in §3–§5 were downloaded
  successfully from `brain-bzh/reve-base` and `brain-bzh/reve-positions`.
- **[ambiguous] Neither repo is currently gated.** The Hub API reports `gated=False`
  for both, although they were described as gated. Either gating was removed, or it was
  never enabled on these two repos (perhaps only on other REVE repos or the
  collection). Access is not a blocker either way.

## 2. HF_HOME

- **Set to `C:\Users\kevin\.cache\huggingface`**, as a **User-level Windows
  environment variable** (`[Environment]::SetEnvironmentVariable('HF_HOME', ..., 'User')`).
  - It persists across shells and reboots for this Windows user.
  - Already-open terminals and VS Code windows will not see it until restarted.
- **Why this path:** it is the folder that already holds the HF login token. Pointing
  `HF_HOME` at a *new* folder would have hidden the token (the token is read from
  `$HF_HOME/token`) and broken authentication. It is outside the repo:
  `C:\Users\kevin\cpg252` is not a prefix of it.
- **[ambiguous] This is user-wide, not project-scoped.** It applies to every project
  under this Windows account. A truly project-scoped setting would mean either setting
  `os.environ` in project code (not allowed at this step) or editing the venv. Say if
  you want that instead.
- **No symlinks, so files are stored twice.** `huggingface_hub` warned that the Windows
  cache cannot use symlinks (Developer Mode is off), so it stores real copies, not links.
  The 277 MB weights could be stored twice if more than one revision is ever fetched.
  Enabling Windows Developer Mode fixes this.
- **braindecode does not use HF_HOME for positions.** It caches its position bank
  under `~/mne_data`, or under its `REVE_POSITIONS_PATH` setting if that is set (§7).

## 3. Commit SHAs (current `main`)

| Repo | Full SHA | Matches the short SHA you have? | Last modified |
|---|---|---|---|
| brain-bzh/reve-base | `dc2a075c287bb2f6c04ee5875bd79535a0f7dba6` | yes (`dc2a075`) | 2026-09-14 09:46:54 UTC |
| brain-bzh/reve-positions | `befa5b57a455b77cf302daf610c2e9ed8140bace` | yes (`befa5b5`) | 2026-02-04 13:59:15 UTC |

All downloads were pinned to these SHAs (`revision=`).

Files in each repo, with sizes in bytes:
- **reve-base:** `model.safetensors` 276,773,456 (not downloaded), `modeling_reve.py`
  16,085, `LICENSE` 17,760, `README.md` 6,424, `config.json` 428,
  `configuration_reve.py` 769.
- **reve-positions:** `positions.json` 59,729, `config.json` 7,719, `model.safetensors`
  6,628 (not downloaded), `README.md` 2,301, `position_bank.py` 973,
  `configuration_bank.py` 277.

## 4. positions.json (reve-positions @ befa5b5)

543 electrode names. The same 543 names, in the same order, are listed under
`position_names` in `config.json`.

**(a) The key for left prefrontal: both casings exist.**
- `"FP1"` is at index 9 and `"Fp1"` at index 66. Their coordinates are identical.
- Case is significant to the lookup (a plain Python dict), so either spelling works;
  `"fp1"` would **not**.
- `"AFp1"` is a different electrode, an intermediate 10-05 site.
- 18 names exist in two casings (e.g. `CZ`/`Cz`, `FZ`/`Fz`, `FPZ`/`Fpz`, `CP1`/`Cp1`).
  All 18 pairs have identical coordinates.

**(b) Fp1 / FP1 coordinates:**
`x = -0.02943670004606247, y = 0.08391710370779037, z = -0.006990000139921904`.
- x is negative on the left, consistent with C3 (x = −0.0654) and C4 (x = +0.0671).
- Fp2 is `[0.02987230010330677, 0.08489590138196945, -0.007079999893903732]`.

**(c) Scale: metres.**
- Distance from the origin ranges from **0.0775 to 0.1219**, with a median of 0.0950,
  about a 9.5 cm head radius.
- Per axis: x −0.0949…0.0949, y −0.1186…0.0949, z −0.0820…0.1002.

**(d) Unknown channel names are silently dropped. No error is raised and no default is
returned.** From `position_bank.py`:

```python
def forward(self, channel_names: list[str]):
    indices = [self.mapping[q] for q in channel_names if q in self.mapping]

    if len(indices) < len(channel_names):
        print(f"Found {len(indices)} positions out of {len(channel_names)} channels")

    indices = torch.tensor(indices, device=self.embedding.device)

    return self.embedding[indices]
```

- Unknown names are filtered out, and the output has *fewer rows than channels*.
- **Correction (found when testing):** for a *single* unknown name the result is not a
  `(0, 3)` tensor. `torch.tensor([])` is a float tensor, so `self.embedding[indices]`
  raises an unhelpful `IndexError`. Silent row-dropping only happens when several
  channels are requested. braindecode's copy has the same line and the same behaviour,
  with `logger.warning` instead of `print` (§7).
- **Implemented in `src/reve_features.py`:** the `IndexError` is turned into an explicit
  error, the returned shape must be `(1, 3)`, and the coordinate is checked.

**[unverified] The HF position bank's runtime values do not come from positions.json.**
`RevePositionBank` creates its `embedding` buffer with `torch.randn(N, 3)` and fills it
from the repo's `model.safetensors` (6.6 KB) when loaded with `from_pretrained`. So the
values used at runtime are the safetensors buffer, not `positions.json`. They are very
likely the same, but confirming it needs that 6.6 KB file, which was not downloaded
under the "no model.safetensors" instruction. braindecode's bank, by contrast, reads
`positions.json` directly (§7).

## 5. License: REVE Responsible Use License v1.0 (reve-base @ dc2a075)

- **Header:** "Effective date: 14 September 2026". This is the same day as the repo's
  last modification.
- **Version applicable to us:** §14 says "A revised License does not retroactively
  replace the version applicable to a Model copy already obtained". Record the SHA
  above as the one obtained.
- **Purpose statement:** "The purpose of this License is to permit broad research,
  commercial, educational, and personal use of REVE while protecting the privacy,
  safety, and fundamental rights of individuals whose data may have contributed to the
  Model or whose data may subsequently be processed using it."

Clauses quoted verbatim, grouped by your three questions.

### Academic and educational use

> **Definitions.** "**Derivative Model**" means, for purposes of this License, any
> modification, adaptation, fine-tune, merge, quantization, pruning, conversion,
> adapter, or other model or artifact based on or incorporating all or part of the
> Model or its parameters.
>
> For clarity, an output or embedding produced through ordinary operation of the Model
> is not, solely for that reason, a Derivative Model.
>
> "**Output**" means any representation, prediction, embedding, feature, or other result
> produced by operating the Model.

> **§2 Acceptance and License Grant.** By downloading, copying, modifying,
> redistributing, operating, deploying, or otherwise exercising rights in the Model
> under this License, You accept and agree to comply with this License.
>
> […] Subject to continued compliance with this License, the Licensor grants You a
> worldwide, non-exclusive, royalty-free license to:
>
> 1. use and operate the Model for research, commercial, educational, or personal purposes;
> 2. reproduce the Model;
> 3. modify the Model and create Derivative Models;
> 4. copy, redistribute, publish, and host the Model and Derivative Models in accordance with Section 5; and
> 5. use and distribute Outputs,
>
> subject in all cases to the restrictions below.

> **§3.2 Identification, Surveillance, and Non-consensual Profiling.** You must not use
> the Model to: […]
>
> c. infer or profile a person's cognitive, emotional, psychological, neurological,
> behavioral, or other sensitive state without a valid research, medical, legal, or
> other appropriate basis and, where applicable, the person's informed consent; or
>
> […] This Section does not prohibit ordinary EEG monitoring, neuroscience research,
> brain-computer-interface research, or clinical use performed with appropriate consent
> or another lawful and ethically appropriate basis.

*Note, not legal advice:* §3.2(c) is the clause most directly on point. Stress
detection infers a "psychological … state". The clause permits it with a valid research
basis and, where applicable, informed consent. That makes the consent and ethics
approval for our own 30-participant collection directly relevant to using REVE on it.

> **§3.5 Unlawful Use.** You must not use the Model in violation of applicable law or
> regulation, including applicable requirements concerning: privacy and personal-data
> protection; human-subject research; […]

> **§4 Data Protection and Security.** Where Your use of the Model involves EEG or other
> information relating to natural persons, You are responsible for ensuring that data
> processing carried out through Your use complies with applicable law.
>
> Where applicable, You must implement reasonable measures appropriate to the
> circumstances, including: […] 2. pseudonymising or de-identifying data where
> reasonably possible; […] 6. obtaining any consent, ethical approval, legal basis, or
> regulatory authorization required for the relevant use; and 7. respecting applicable
> rights of data subjects.

> **§9 Medical and Professional Use.** The Model is provided as a research
> machine-learning artifact. […] The Model must not be treated as a substitute for
> professional medical judgment.

### Publication of derived results

> **§5.4 Outputs.** Outputs may be used, shared, or distributed provided that doing so
> does not:
>
> a. disclose personal data obtained through conduct prohibited by this License; or
>
> b. otherwise violate this License or applicable law.

> **§8 Attribution and Notices.** You must retain copyright, attribution, and License
> notices included with copies of the Model in Your possession or distributed by You.
>
> If You publish scientific work materially relying on the Model, You are requested to
> cite the associated REVE publication and identify the Model version used.
>
> REVE was developed by the BRAIN (BRoader Artificial Intelligence) research team,
> Lab-STICC (CNRS UMR 6285), at IMT Atlantique.
>
> You may not use the names, logos, or trademarks of IMT Atlantique, BRAIN, Lab-STICC,
> CNRS, or individual contributors to imply endorsement, certification, or sponsorship
> without permission.

> **§3.1 (last paragraph).** Nothing in this Section prohibits aggregate scientific
> analysis that is not intended, and is not reasonably likely, to identify or recover
> information concerning particular individuals.

### Redistribution

> **§5.1 Redistribution of the Model and Derivative Models.** You may copy,
> redistribute, publish, host, or otherwise make available the Model or a Derivative
> Model, including fine-tuned, adapted, quantized, converted, merged, or otherwise
> modified versions, provided that:
>
> a. You provide recipients with a copy of this License and clearly state that the
> Model or Derivative Model is subject to this License;
>
> b. You preserve applicable copyright, attribution, and License notices relating to the
> original Model;
>
> c. if You distribute a Derivative Model, You clearly identify that it has been
> modified from REVE and do not represent the Derivative Model as an official model
> produced, validated, or endorsed by the Licensor unless the Licensor has expressly
> authorized such representation;
>
> d. You provide, where reasonably practicable, sufficient information to identify the
> original REVE model or checkpoint from which the Derivative Model was created and
> describe any material modifications;
>
> e. You do not impose terms on the Model or Derivative Model that purport to permit
> uses prohibited by Section 3 of this License; and
>
> f. You remain responsible for modifications, additional training data, fine-tuning,
> deployment, redistribution, or other processing performed by You.

> **§5.2 Internal Use.** You may provide access to the Model or a Derivative Model to
> Your employees, collaborators, and contractors for activities performed on Your
> behalf, provided that they are informed of the applicable restrictions under this
> License.

> **§6 Withdrawal of a Model Version.** […] the Licensor may designate that Model
> version as **Withdrawn**. […] Unless immediate cessation is reasonably required by
> law, regulation, a competent authority, or an applicable third-party right, the
> effective date should be no earlier than thirty (30) days after publication of the
> notice.
>
> On the effective date, the rights granted by this License with respect to the
> Withdrawn Model version terminate. This termination also applies to a Derivative
> Model to the extent that it incorporates the Withdrawn Model or its parameters.
>
> You must cease using, deploying, and redistributing the affected Model or Derivative
> Model and delete copies in Your possession or control, except for copies that You are
> legally required to retain.

> **§12 Third-Party Materials.** This License applies only to the Model and other
> materials expressly identified as being distributed under it. It does not grant
> rights in: the datasets used to train or evaluate the Model; […]

> **§15 Governing Law.** This License is governed by the laws of France […]

*Notes, not legal advice, on what this means for the repo:*
- **Weights must stay out of git.** The repo would need §5.1's conditions if it ever
  contained the weights, or a fine-tuned head that "incorporat[es] all or part of the
  Model or its parameters".
- **Embeddings are Outputs, not a Derivative Model.** Using frozen-encoder embeddings
  as features and publishing the metrics falls under §2.5 and §5.4.
- **Withdrawal risk:** §6 means a mid-project withdrawal could require deleting the
  weights and any fine-tuned derivatives. Embeddings already computed are Outputs and
  §6 does not mention Outputs. [ambiguous]

### Required citation format

- **No BibTeX or fixed citation format is given** in `LICENSE` or in either README.
- **What is asked:** §8 *requests* (not requires) citing "the associated REVE
  publication" and identifying the model version.
- **The publication:** the model card links the paper as arXiv **2510.21585**
  (`https://arxiv.org/abs/2510.21585`), with the project page at
  `https://brain-bzh.github.io/reve/`.
- **Suggested version identifier:** `brain-bzh/reve-base@dc2a075c287bb2f6c04ee5875bd79535a0f7dba6`.
- **[ambiguous]** The citation itself (authors, venue) should be taken from the arXiv
  page, which was not fetched.

Also relevant: the model card reports a **MentalArithmetic** (EEGMAT) accuracy of
**0.766** fine-tuned and **0.74** linear-probe. That is plain accuracy, not balanced
accuracy, on full-montage data.

## 6. This machine

| | |
|---|---|
| Project Python | 3.12.7 (`.venv`) |
| CPU | Intel Core i9-13900H, 14 cores / 20 threads |
| RAM | 15.7 GB total; **2.0 GB free** at the time of the check |
| GPU | NVIDIA GeForce RTX 3050 4GB Laptop GPU, **4096 MiB VRAM**, driver 581.57 (plus Intel Iris Xe integrated) |
| Disk | 326.6 GB free on C: |
| CUDA from Python | **Not currently usable.** The venv has no PyTorch at all. The only PyTorch on the machine is Anaconda's `2.9.1+cpu`: `torch.version.cuda = None`, `cuda.is_available() = False`. The GPU and driver are present, so a CUDA build of PyTorch would be needed to use it. |

**Is local frozen-encoder inference viable? Very likely yes, even on CPU.** This is an
estimate, not a measurement:
- **Model size.** `config.json`: depth 22, embed_dim 512, 8 heads, patch_size 200,
  patch_overlap 20. The weights file (276.8 MB at float32) implies roughly 69 M
  parameters.
- **Patches per window.** `modeling_reve.py` cuts the signal into patches of 200
  samples with a step of 180. A (1, 5000) window therefore gives (5000 − 200) // 180 + 1
  = **27 patches**, so 27 tokens for one channel. The last 120 samples (0.6 s) are not
  covered by any patch.
- **Compute.** About 2 × 69 M × 27 ≈ 3.7 GFLOP per window, so a few thousand windows
  (our current total is about 1,300: EEGMAT 568, SAM 40 480, Nirabi 248) is a few TFLOP.
  On this CPU that is on the order of minutes.
- **GPU.** The 4 GB RTX 3050 would hold the 277 MB weights comfortably at batch sizes
  well above 1.
- **Memory is the thing to watch.** Only 2 GB of RAM was free at check time. Loading
  the model needs roughly 0.3 GB for weights, plus PyTorch overhead.
- **Colab is not needed for frozen-encoder inference.** Fine-tuning all 69 M parameters
  is a different question and was not assessed.

## 7. braindecode

- **Installed?** No: not in the project venv, nor in either system Python.
- **Latest on PyPI:** **1.8.1** (`pip index versions braindecode`). It requires
  Python ≥ 3.11 (the venv's 3.12.7 qualifies), plus `torch>=2.0`, `torchaudio>=2.0`
  and `torchinfo`.
- **`models.REVE` exists in 1.8.1.** It was confirmed by downloading the 1.8.1 wheel
  (not installed) to a scratch folder and inspecting it: `braindecode/models/reve.py`
  defines `class REVE(EEGModuleMixin, nn.Module)`, and `braindecode/models/__init__.py`
  has `from .reve import REVE`. Its docstring shows
  `REVE.from_pretrained("brain-bzh/reve-base")`.

**How braindecode's REVE differs from the HF reference code:**
- **Position bank source:** `braindecode.models.reve.RevePositionBank` downloads
  `positions.json` from
  `https://huggingface.co/brain-bzh/reve-positions/resolve/main/positions.json`.
  - That is **`main`, not a pinned SHA**: the bank can change underneath us unless
    `url=` is pinned to `befa5b5…`.
  - It is cached as `reve_positions.json` under `REVE_POSITIONS_PATH`, or `~/mne_data`
    if that is not set, **not** under `HF_HOME`.
  - It reads `positions.json` values directly, not the safetensors buffer.
- **Unknown channel names:** dropped silently, with only a
  `logger.warning("Found N positions out of M channels")`, exactly as in the HF code.
- **Input preprocessing:** the docstring says *"Input data must be sampled at
  **200 Hz** to match pretraining. The model applies z-score normalization followed by
  clipping at 15 standard deviations internally during pretraining-users should apply
  similar preprocessing."*
  - The HF `modeling_reve.py` `forward` does no normalisation itself (`eeg = eeg.float()`
    and then patching).
  - **[ambiguous]** Whether the z-score is per channel or per window, and over what
    span, is not stated here. It should be taken from the paper before the loader
    feeds REVE.
  - Our npz windows are in µV, already high-passed at 0.5 Hz and mean-removed, but
    **not** z-scored.
- **Weights loading:** `REVE.from_pretrained` in braindecode was not traced; it is not
  known whether it pins a revision or loads `reve-base`'s safetensors directly.
  **[unverified]**

## 8. Open questions before writing code

1. **Gating:** confirm whether the `gated=False` status matches your expectation (§1).
2. **HF_HOME scope:** is a user-wide setting acceptable, or do you want it scoped to the
   project (§2)?
3. **Position values:** may the 6.6 KB `reve-positions` `model.safetensors` be
   downloaded, to check its buffer equals `positions.json` (§4)?
4. **REVE input normalisation:** take the exact z-score definition from arXiv
   2510.21585 (§7).
5. **Library choice:** HF `trust_remote_code` (needs `transformers` and `einops`, which
   are not installed) or braindecode 1.8.1 (needs `torch`). Either way, pin `reve-base`
   to `dc2a075…` and the positions to `befa5b5…`.
6. **PyTorch build:** CPU-only (enough for frozen inference) or CUDA, to use the
   RTX 3050.
