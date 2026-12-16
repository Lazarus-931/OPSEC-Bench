# Evidence and assets

For commercial cuts, see the [product tables and rights review](COMMERCIAL.md) and [source manifest](evidence/commercial/references.json). The references below document the earlier development studies.

The [machine-readable source log](evidence/sources.json) pins each cutter reference by SHA-256 and PDF page. Run `python -m opsec_bench.verify_sources` to download those references and check the cited passages. A change to the bytes requires review.

| Input | Use and limits |
|---|---|
| HDWR paperCUT-N2205 [English](https://cdn.hdwrglobal.com/b2b/paperCUT-N2205/FILES/paperCUT-N2205_MANUAL_EN_20240319.pdf#page=3) and [Polish](https://cdn.hdwrglobal.com/b2b/paperCUT-N2205/FILES/paperCUT-N2205_MANUAL_PL_20240306.pdf#page=3) manuals | Same manufacturer, two editions. Page 3 lists 1 × 1 mm, P-7 and a 230 mm throat. Neither edition gives internal geometry or sample measurements. |
| [ISO/IEC 21964-2 preview](https://cdn.standards.iteh.ai/samples/72200/446b080d7464421fb84b4627fa792b48/ISO-IEC-21964-2-2018.pdf#page=6) | Regular P-7 dimensions on printed page 2. Checks in this repository apply to generated geometric particles only. |
| [US20080115647A1](https://patentimages.storage.googleapis.com/97/dc/15/9018863eb86964/US20080115647A1.pdf#page=17) | A rotary pitch model from a different design. |
| [Wood Table](https://polyhaven.com/a/wood_table) by Dimitrios Savva, Poly Haven, CC0 | [2K diffuse JPEG](https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/wood_table/wood_table_diff_2k.jpg) cached in evidence/assets. A central 560 mm square at the published scale supplies the table texture. |
| IRS [1099-NEC](https://www.irs.gov/pub/irs-pdf/f1099nec.pdf#page=3) and [1040](https://www.irs.gov/pub/irs-pdf/f1040.pdf#page=1) | Scaled renderings of 2026 Copy 1 and page 1 respectively, with invented entries and visible sample labels. Source hashes in [records.py](opsec_bench/records.py). Current IRS URLs may roll over. The fixed experiment uses the archived [sample PDF](output/pdf/records.pdf) and exact RGB prints. |

The transcript, poster, other documents and their contents are original synthetic fixtures. No physical shredded documents were used. The [reference post](https://x.com/thijs/status/2132926162313920640) motivates the task. Its media are excluded from the dataset.
