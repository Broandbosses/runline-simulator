# Real-World Market & Launch Traction Analysis for Runline (`runline.space`)

This document grounds `runline-simulator`'s launch-traction and conversion funnel in empirical ELN adoption research, SaaS product-led growth (PLG) benchmarks, competitor pricing/footprint data, and our collected scholarly/community signals.

---

## 1. Starting Popularity & Cold-Start Awareness
* **Day-1 Unaided Brand Awareness (`~0.1%–0.5%`):** As a newly launched standalone platform (`runline.space`), Runline starts with virtually zero unaided brand awareness compared to deeply entrenched incumbents:
  * **GraphPad Prism** (`703,318` PubMed Central full-text mentions in our collected snapshot) holds a near-monopoly in academic biological/preclinical plotting and curve fitting (`$142–$213/yr` student; `$265–$360/yr` academic standard/pro).
  * **Microsoft Excel / Word / Google Workspace + Paper** (`247,215` PMC mentions for Excel alone) remain the true #1 incumbent across academia and small labs (`~22%` of non-ELN labs cite cultural resistance/training; `~28%` cite migration fear).
  * **Benchling** (`3,660` PMC mentions; free Academic notebook/molecular tools, commercial contracts typically `$15k–$20k+/yr` for small teams and `$50k–$100k+/yr` + `$10k–$20k` onboarding at enterprise/GxP scale) dominates funded biotech/pharma R&D, though industry surveys report `71%–84%` struggle with legacy ELN configuration rigidity and `>50%` still battle Excel/file silos ("paper-on-glass").
  * **Broader Competitor Landscape Modeled in `behavioral_seed.json` & `scorecard_1_10`:**
    * *Academic / FAIR / Open-Source ELNs:* **LabArchives** (entrenched in campus IT/DMPs; digital binder feel), **SciNote** (task/project hierarchy, 21 CFR Part 11 scaling, team paywall), **RSpace** (FAIR data & institutional repositories, block minimums), **eLabFTW** (free AGPL-3.0 self-hosted, IT maintenance overhead), and **protocols.io** (free public DOI methods; paid private team workspaces).
    * *Pharma / Enterprise ELN & Stats:* **Revvity Signals Notebook** (`~$1,425/user/yr` standard commercial; chemistry/ChemDraw & validated R&D), **JMP (SAS)**, **OriginPro**, and **IBM SPSS**, alongside free statistical GUIs (**JASP / jamovi**) and code workbenches (**RStudio / Posit / Quarto**, **Python / Jupyter**).
    * *AI Literature Copilots & Reference Managers:* **Elicit** (`$0` / `~$49/mo` Pro), **Consensus** (`$0` / `~$12–$20/mo`), **SciSpace** (`$0` ~100 credits / `~$12–$20/mo` ~1,200 credits—closely mirroring Runline's credit-tier structure), plus **Zotero** (`$0` / `$20/yr`), **Paperpile** (`~$3–$4.15/mo`), and **EndNote** (`~$250–$275`).
* **Implication for Simulation:** Earlier versions of `runline-simulator` evaluated personas as if **100% of the market discovered and evaluated Runline simultaneously**. The market-traction layer separates **latent product-market fit (among aware evaluators)** from **real-world launch traction (reach × visit × signup × activation × paid conversion × retention)**.

---

## 2. Launch Channel Dynamics (When Pushed Into the Real World)

### A. Tech & Science Social Spike (`Show HN`, `r/labrats`, `r/biotech`, `r/bioinformatics`, `r/rstats`, Mastodon)
* **Traffic & Intent Profile:** Generates a concentrated Day-1/Week-1 visitor spike, heavily skewed toward curious onlookers, devs, students, and skeptics outside the core ICP.
* **Conversion & Churn Reality:** SaaS Show HN benchmarks show visitor-to-signup conversion drops to **1%–3%** during viral spikes, and Month-1 churn is **2x–3x higher** (`8%–12%`/mo vs. `3%–5%` baseline) as novelty signups test the UI for 10 minutes and bounce.
* **Predictable Real-World Community Reactions:**
  1. *Startup longevity skepticism:* *"What happens to my lab notebook if Runline shuts down in 2 years?"* -> Runline's **`runline-export v1`, RO-Crate, BagIt manifests, and Run Certificates** directly answer this if highlighted upfront.
  2. *Compliance & geo-block pushback:* EU/EEA/UK/CH researchers immediately bounce on the U.S.-only block; clinical/pharma users flag missing HIPAA/BAA, SOC 2, and 21 CFR Part 11.
  3. *Bench usability friction:* Wet-lab users on `r/labrats` scrutinize desktop-only browser support (no mobile/tablet/offline hood/cold-room mode) and missing `.docx` export for advisor/PI review.
  4. *AI privacy & false-positive skepticism:* Biotech/genomics researchers question Justin AI's cloud handling and balk at false-positive blocking on `"unpublished"` or routine sequence/structure inputs.

### B. High-Intent Organic Search & Scientific Niche Discovery
* Queries like *"free GraphPad Prism alternative"*, *"NIH DMP reproducible ELN"*, *"RO-Crate electronic lab notebook"*, and *"Benchling pricing alternative"* bring high-intent researchers converting at **4%–9%** visitor-to-signup.
* Here, Runline Individual Pro (**$180/yr** or **$18/mo**, 7-day no-card trial, 2,000 AI credits, 50 GB) meaningfully undercuts **GraphPad Prism Academic Standard ($265/yr)** and **Academic Pro ($360/yr)** while bundling protocol timers, run capture, literature Analyzer, and Quantify stats.

### C. Bottom-Up Word-of-Mouth (Viral K-Factor)
* **Academia (`k ≈ 0.18–0.28`):** Grad students, postdocs, and undergrads adopt Community (`$0/mo`, 100 AI credits, 2 GB) or 7-day Pro trials and share protocols/plots with labmates—throttled if PIs demand `.docx` files or if free `100` AI credits / `2 GB` fill up quickly.
* **Industry (`k ≈ 0.04–0.08` baseline):** Bottom-up viral spread stalls almost completely until **`Lab` / `Lab Pro` / `Compliance`** tiers + SOC 2 / 21 CFR Part 11 ship, because corporate InfoSec/QA blocks individual-seat rollouts.

---

## 3. Empirical SaaS PLG Funnel Benchmarks Used in `market_traction_seed.json`

| Funnel Stage | Empirical SaaS / ELN Benchmark | Runline Modeling Rule |
|---|---|---|
| **Day-1 Unaided Awareness** | `0.2% – 0.8%` | Starts at `0.5%`, expands across launch waves + WOM (`k`-factor) |
| **Aware -> Site Visit** | `18% – 35%` | Driven by hook feature appeal & incumbent pain |
| **Visitor -> Free/Trial Signup** | `1%–3%` (Show HN spike) / `4%–8%` (PLG median) | Gated by hard blockers (`geo`, `HIPAA`, `SOC 2`, `Coming soon`) |
| **Signup -> Activation ("Aha!")** | `25% – 45%` | Penalized by desktop-only, no `.docx`, Quantify bundle limits, Justin triggers |
| **Activated Trial/Free -> Paid Pro** | `3%–5%` freemium / `4%–8%` no-card trial (`10%–15%` if activated) | Activated users convert at `~4x` unactivated users, gated by WTP vs `$18/mo` |
| **Monthly Logo Churn** | `3%–5%` SMB/prosumer (`2x–3x` on Show HN spikes) | Reduced by open exports + Quantify stickiness; raised by friction |

---

## 4. Sources Grounding These Benchmarks
* **ELN Adoption & "Paper-on-Glass" Silos:** Future Market Insights, Sapio Sciences / Medicine Maker ELN surveys (`71%–84%` configuration friction, `65%` experiment duplication, `>50%` pharma data silos), Danaher / Excelra life-science data reports.
* **Competitor Pricing & Market Position:** GraphPad official academic pricing (`$142–$213/yr` student, `$265–$360/yr` academic); Benchling commercial/academic tier analyses (`$15k–$20k+/yr` startup minimum, `$50k–$100k+/yr` enterprise).
* **PLG Conversion & Launch Traffic:** ChartMogul / ProductLed / Userpilot B2B SaaS benchmarks (opt-in no-card trials `4%–8%` median, `10%–15%` top quartile; freemium `3%–5%`; `3x–5x` activation multiplier; `3%–5%` SMB monthly churn; `1%–3%` Show HN visitor conversion & `2x–3x` M1 churn).

---

## 5. Deep-Research Launch Mechanics (Day-1 -> D7 -> D30 -> Institutional Lag)
Additional empirical findings incorporated into `src/simulate/market.py` and `src/simulate/interventions.py`:

1. **Mid-Project Lock-In & "Shadow Conversion" (`r/labrats` & Show HN):**
   * Active wet-lab and computational researchers strongly resist migrating mid-experiment or mid-manuscript ("changing the engine while flying the plane"). Roughly **60%–70%** of intrigued unblocked researchers defer migration until their next project, rotation, or semester—generating **shadow bookmarks** (delayed conversion weeks later) rather than Day-1 signups.
2. **Academic Semester Seasonality & 4–9 Month Procurement Gate:**
   * **Fall (`fall_chaos`):** September onboarding & grant chaos suppresses lab-wide rollouts (`0.72x` readiness). **Spring (`spring_pilot`):** Moderate pilot window (`1.0x`). **Summer (`summer_golive`):** Peak lab migration/training window (`1.32x` readiness).
   * Even when bottom-up individuals trial Runline (`$0` or `$18/mo`), institutional university IT Vendor Risk Assessments (VRA) and biotech InfoSec reviews introduce a **4–9 month deployment lag** whenever multi-seat, HIPAA, or SOC 2 / Part 11 data is involved.
3. **D1 -> D7 -> D30 Retention Curve & Empty-State Drop-Off:**
   * Productivity SaaS benchmarks show median user retention of **D1 `20%–30%` -> D7 `10%–15%` -> D30 `4%–8%`**, with **~62.5% failing to activate** ("Two-Thirds Problem") and **98% of users who miss first value within 14 days permanently churning**.
   * For technical/scientific launches, forcing account creation before trying a sample protocol/Quantify plot/RO-Crate export collapses conversion (`0.60x`), whereas an **immediate <10-second interactive sandbox + pre-populated templates** (`no_signup_interactive_sandbox`) protects D1/D7 activation.

---

## 6. Real-World Tool Adoption Ratios & 500,000-Persona Cohort Calibration
To align the 500,000 synthetic personas (`seed=42`, `data/personas/personas.jsonl`) with real-world software adoption across academia, industry biotech/pharma, and government/nonprofit labs, tool-stack weights in `data/seeds/behavioral_seed.json`, `data/cache/resolved_priors.json`, and `src/generate/sampler.py` (`_sample_tool_stack_for_sector`) were calibrated against published ELN surveys, campus IT environmental scans, PubMed Central software text-mining benchmarks, and AI literature tool reports:

### Empirical Market Dynamics Applied
1. **Academic Labs (`260,266` personas; `52.05%` of cohort):**
   * Historical & mid-2020s university environmental scans show **~70%–80%** of academic labs rely primarily on paper notebooks, Excel/Google Sheets, Word/Docs, GraphPad Prism, or R/Python/SPSS scripts, while only **~20%–30%** actively operate formal campus or lab ELNs.
   * **Realized Academic Cohort:** `21.21%` formal ELN/LIMS (`6.28%` LabArchives, `4.94%` Benchling, `3.40%` eLabFTW, `3.20%` SciNote, `2.27%` RSpace, `0.62%` Revvity Signals, `0.50%` Custom LIMS) plus `4.22%` protocols.io hybrids, vs. `74.56%` non-ELN stacks (`14.56%` paper/sheets, `12.22%` Word/Excel, `11.22%` Prism+Paper, `9.13%` Google Workspace, `7.43%` RStudio/SAS/SPSS/Quarto, `7.15%` Excel/Folders+R, `6.54%` AI Literature Copilot+Zotero, `6.31%` OneNote/Notion+Python/R).
2. **Commercial Biotech / Pharma / Clinical Diagnostics Wet-Lab Industry (`149,007` personas; total Industry `197,293` / `39.46%`):**
   * Regulated pharma, CROs, diagnostics, and venture-backed biotechs heavily standardize on formal ELN/LIMS due to 21 CFR Part 11 and IP defensibility (~63%–70%+ formal ELN/LIMS), while agile agtech/testing labs and consulting biostatisticians retain Excel, R/SAS/SPSS, and custom scripts.
   * **Realized Wet-Lab Industry Cohort (`biotech_startup` / `pharma_cro` / `diagnostics_clinical_lab`):** `63.78%` formal ELN/LIMS (`26.82%` Benchling, `15.34%` Custom LIMS, `9.85%` Revvity Signals, `9.70%` SciNote, `1.07%` LabArchives, `0.52%` eLabFTW, `0.48%` RSpace) plus `2.43%` protocols.io SOP hybrids, vs. `33.79%` non-ELN/code/statistical stacks.
3. **Government & Nonprofit Labs (`42,441` personas; `8.49%` of cohort):**
   * Public health agencies and national labs skew more toward `RStudio / SAS / SPSS / Quarto` (`12.15%`), institutional ELNs (`LabArchives` `8.20%`, `Benchling` `5.29%`, `SciNote` `4.36%`, `RSpace` `2.91%`, `Custom LIMS` `2.96%`, `eLabFTW` `2.16%`), and Excel/Word/Prism (`~55%`).
4. **Full 500,000-Persona Realized Distribution (`seed=42`):**

| Segment ID | Primary Stack | Overall Cohort (`500,000`) | Academic (`260,266`) | Wet-Lab Industry (`149,007`) | Govt / Nonprofit (`42,441`) |
|---|---|---:|---:|---:|---:|
| `dedicated_eln_competitor` | Benchling + Prism + Zotero | `12.04%` | `4.94%` | `26.82%` | `5.29%` |
| `no_specialized_software` | Paper binder + Excel / Google Sheets | `10.10%` | `14.56%` | `2.79%` | `11.34%` |
| `office_suite_only` | Microsoft Word + Excel | `9.50%` | `12.22%` | `4.26%` | `10.22%` |
| `prism_hybrid` | Paper/Word/Docs + GraphPad Prism + Zotero | `8.94%` | `11.22%` | `5.16%` | `9.94%` |
| `statistical_workbench` | Quarto/R Markdown + RStudio/SAS/SPSS | `7.97%` | `7.43%` | `6.16%` | `12.15%` |
| `office_plus_r` | Excel + shared folders + R/JASP + EndNote | `6.67%` | `7.15%` | `4.93%` | `8.59%` |
| `google_workspace_only` | Google Docs + Drive + Sheets | `6.66%` | `9.13%` | `2.23%` | `7.41%` |
| `general_notes_code` | OneNote/Notion/Obsidian + Python/Jupyter/R | `5.97%` | `6.31%` | `4.64%` | `6.24%` |
| `project_eln_competitor` | SciNote + Prism/R + Zotero | `5.89%` | `3.20%` | `9.70%` | `4.36%` |
| `enterprise_lims` | Custom LIMS + SOP binders + JMP/OriginPro/SPSS | `5.70%` | `0.50%` | `15.34%` | `2.96%` |
| `ai_literature_stack` | OneNote/Docs + Elicit/SciSpace/Consensus + Zotero | `5.33%` | `6.54%` | `3.62%` | `4.37%` |
| `academic_eln_competitor` | LabArchives + Prism/Excel + Zotero/EndNote | `4.40%` | `6.28%` | `1.07%` | `8.20%` |
| `protocols_io_hybrid` | protocols.io + Word/Drive + Prism | `3.50%` | `4.22%` | `2.43%` | `3.31%` |
| `pharma_signals_competitor` | Revvity Signals Notebook + JMP/Prism + EndNote | `3.50%` | `0.62%` | `9.85%` | `0.52%` |
| `open_source_eln_competitor` | eLabFTW (self-hosted) + JASP/jamovi/R | `2.17%` | `3.40%` | `0.52%` | `2.16%` |
| `fair_eln_competitor` | RSpace + R/Prism + Zotero/Dataverse | `1.65%` | `2.27%` | `0.48%` | `2.91%` |
