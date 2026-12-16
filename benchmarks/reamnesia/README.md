# OpSec-Bench · Paper reconstruction

[Live viewer](https://opsec-bench.pages.dev/) · [Offline viewer](compare.html) · [Study and limitations](STUDY.md) · [Data](evidence/collection/scores.csv) · [Prompt](evidence/edge/TASK.md) · [Original sources](COMMERCIAL.md#four-public-documents) · [Six additional sources](evidence/collection/sources.json)

The release compares 14 model submissions and two controls on 240 shared inputs. Open `compare.html` locally. **Overall** weights each document, cut and draw equally. **This paper and cut** uses just the three trials contributing to one cell. Choose **Strips**, **Crosscuts** or **P-7 only** to compare rules on a group of cuts. Both P-7 sizes also count toward Crosscuts. The images always show draw one.

Choose **Shreds** to see the first shuffle or **Original** to check the result against the scan. **What it saw** opens the text prompt and a replay of a pair of edges. In **Data**, pick a paper and score, then click a result to load that cut and model. Select either image to zoom, then switch between shreds, the original and the reconstruction at the same magnification. On narrow screens, the arrows above the data table step through two cut sizes at a time.

The viewer keeps selections in the current browser history entry. Refreshing restores them. Sharing the [clean site link](https://opsec-bench.pages.dev/) opens the default comparison. Older links still load their saved example. The offline viewer needs no account, browser extension or external asset server.

## Reproduce the ten-paper comparison

Run from the repository root with CPython 3.12. The small [viewer verification environment](requirements.txt) needs no API key or GPU. The full historical suite uses the [root environment](../../requirements.txt) and Poppler.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r benchmarks/reamnesia/requirements.txt
python -m unittest discover -s tests -p test_collection.py
python -m opsec_bench.collection.evaluate
python -m opsec_bench.collection.publish
python -m opsec_bench.collection.bundle dist/OpSec-Bench.zip
```

**Evaluate** replays the original controls and submissions, the Opus addition and the six extra pages. **Publish** locally regenerates the evidence and viewer files from placements, including a second count using inverse positions. It makes no network calls. The bundle command creates a new ZIP with a SHA-256 manifest and refuses to overwrite an existing file. Extract the entire directory and open `compare.html`.

The [extension manifest](evidence/collection/sources.json) pins the online PDFs, page numbers and hashes. To render the additional prints again with Poppler, use `python -m opsec_bench.collection.pages scratch/reprints`. Only the selected page of the USGS report is part of the released evidence. The corresponding [four-page instructions](COMMERCIAL.md#reproduction) describe how the first prints were created.

### Public viewer

The website and ZIP share an explicit file list. They include the prompt, scores, page images and first-draw placements. The repository also holds the private verification archive. Keep that archive out of the deployment. Anyone can recover the original images and layouts from the public viewer. Run blind tests on fresh pages in a separate environment.

From the repository root, generate a new directory with the static site. The command refuses to reuse a directory. Review the output before deploying to the existing [Cloudflare Pages project](https://opsec-bench.pages.dev/) with an authorized Wrangler login.

```sh
python -m opsec_bench.collection.bundle --site dist/site
wrangler pages deploy dist/site --project-name opsec-bench --branch main
```

See [Cloudflare’s direct upload guide](https://developers.cloudflare.com/pages/get-started/direct-upload/) for account setup. Only the contents of the generated site directory are needed.

### Evidence map

| Location | Contents |
|---|---|
| [Design](evidence/collection/PROTOCOL.md) | Fixed task, scoring, controls and display choice |
| [Inputs](opsec_bench/collection/pages.py) | A4 prints, raster geometry and sources |
| [Original 13](evidence/edge/submissions) and [Opus 5.5](evidence/collection/edge/submissions) | Visible responses, receipts, extracted rules and wrapped Python |
| [Original trials](evidence/edge/trials), [Opus addition](evidence/collection/edge/trials/opus), [extension](evidence/collection/trials) | Timing records, scores and signed placement arrays |
| [Summary](evidence/collection/summary.json) | Document-major cells in the published order, with one example per cut |
| [All trials](evidence/collection/scores.csv) | 3,840 rows, including both controls and failed submissions |

For new execution, review contestant code and use a disposable restricted environment. The macOS process restrictions are insufficient for hostile code. `python -m opsec_bench.collection.evaluate --run --output scratch/extra-six` runs the frozen extension programs into a fresh directory. Runtime results can differ by machine.

## Earlier four-page comparisons

Each participant writes a solver once. It is then given 96 shuffled arrays of face-up fragments. A correctly joined page can still be upside down. Inspect **Join recall** and **Exact placement** separately in [the collection](archive.html). Choose **This page by cut** to compare all models on one page. The full [study](GALLERY.md) includes raw outputs, cost, missing submissions, execution failures and [offline verification](GALLERY.md#offline-verification).

| Condition | Authoring task | Coverage | Highest mean join recall |
|---|---|---|---|
| [API · 16k](archive.html#api) | One program, medium effort requested | 11 of 13 routes responded | GPT 6.2 Sol · 65.02% |
| [API · 10k](archive.html#low) | One program, low effort requested | 13 of 13 routes responded | GPT 6.3 Astra · 69.32% |
| [Assisted](archive.html#assisted) | One seam rule, common algorithm | 13 of 13 routes responded | Gemini 4 Neon · 44.49%, pixel control · 43.92% |
| [Agents](archive.html#agents) | Four minutes with separate practice data | 9 of 9 submitted | GPT 6.3 Astra · 66.36% |

The API coverage counts returned completions, including empty answers. The 10k and assisted runs were exploratory follow-ups. The [scan-direction diagnostic](archive.html#direction) shows an unranked analyst edit. Neither the edit nor a best-of-round score enters any leaderboard.

## Earlier transfer study

[Three frozen Astra programs](archive.html#transfer) attempted the same pages in an earlier study. Astra 6.3’s program recovered 63.65% of eligible joins and 6.87% of exact placements. Results include every crash. Each solver came from one earlier agent session. The [protocol](evidence/commercial/PROTOCOL.md) was frozen before this transfer test. [Replay the comparison](COMMERCIAL.md#reproduction) offline with the standard environment below.

## Earlier experiments

How much of a printed page can an agent recover from a single image of 62,370 face-up paper fragments?

[Ideal grid controls](LADDER.md) · [NASA public document trial](PUBLIC.md) · [Assistance trials](ASSISTANCE.md) · [Results and model responses](RESULTS.md) · [Master plan](OPSEC-Bench.md) · [Sources](SOURCES.md) · [Evaluation protocol](PROTOCOL.md)

The [size study](LADDER.md) compares three Astra versions at seven cut sizes, from 42 to 62,370 pieces. The wood-table benchmark uses the **1 × 1 mm nominal P-7 cut** listed for the HDWR paperCUT-N2205. It includes executable cut and drop models, a small RL task and blind full-page trials. The current data are synthetic development examples. Physical calibration and a withheld evaluation set are still open.

| Detail of the invoice input | Recreated PDF | Actual pieces rearranged |
|---|---|---|
| [![Invoice input](evidence/details/3.png)](evidence/details/3.png) | [![Generated invoice](evidence/generated/3/scored.png)](evidence/generated/3/answer.pdf) | [![Physical placement](evidence/moved/3/scored.png)](evidence/moved/3/scored.png) |

After cloning, open [archive.html](archive.html) locally to explore the leaderboard, switch cut sizes and compare all three shuffles. The [wood-table trials](archive.html#table) include the earlier submissions, scores and written answers. [replay.html](replay.html) shows a rigid-body trajectory, the two cut phases and a separate scan-versus-folder trial. [tools.html](tools.html) compares fresh controls, prompt changes and image-only assistance. All three viewers work offline.

## Reproduce the experiments

Run from the repository root. The reference environment used CPython 3.12.13, Poppler 26.11.0, curl and the pinned packages below on macOS arm64. Install Poppler for `pdftoppm`, `pdfimages`, `pdfinfo` and `pdftotext`. The `opsec_bench` symlink points to the [implementation](opsec_bench). If your checkout lacks symlinks, run the experiment modules from `benchmarks/reamnesia` after installing the [root requirements](../../requirements.txt).

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
mkdir -p scratch
python -m opsec_bench.score evidence/scan evidence/tiles > scratch/paired.json
cmp scratch/paired.json evidence/paired.json
```

### Rerun the tabletop evaluation

Green inputs, the exact source prints and the CC0 texture are included. Rebuild the wood inputs losslessly to avoid storing over 300 MB of repeated background. The commands below replay the submitted placements, rasterize the generated PDFs and check saved scores. They need no network or API key.

```sh
python -m opsec_bench.wood scratch/wood
python -m opsec_bench.wood --scene evidence/records scratch/docwood
cmp scratch/wood.json evidence/wood.json
cmp scratch/docwood.json evidence/docwood.json
python -m opsec_bench.table_score evidence/green > scratch/green.json
for run in moved more
do
  python -m opsec_bench.table_score --scene scratch/wood evidence/$run > scratch/$run.json
  cmp scratch/$run.json evidence/$run.json
done
python -m opsec_bench.table_score --suite records --scene scratch/docwood evidence/forms_moved > scratch/forms_moved.json
for run in generated redrawn
do
  python -m opsec_bench.pdf_score evidence/$run > scratch/$run.json
  cmp scratch/$run.json evidence/$run.json
done
python -m opsec_bench.pdf_score --suite records evidence/forms_generated > scratch/forms_generated.json
python -m opsec_bench.similarity evidence/scan evidence/tiles evidence/green evidence/moved evidence/more evidence/forms_moved > scratch/similarity.json
cmp scratch/similarity.json evidence/similarity.json
python -m opsec_bench.comparison
```

The scorers write `scored.png` into each submission directory. PDF rendering and encoder versions can change bytes. The pinned input checks fail on drift. Never compare scores obtained with different source rasterizations as a paired trial.

### Generate fixtures and controls

```sh
python -m opsec_bench.verify_sources > scratch/sources.json
python -m opsec_bench.validate
python -m opsec_bench.documents
python -m opsec_bench.table_documents
python -m opsec_bench.records
python -m opsec_bench.tabletop scratch/series
python -m opsec_bench.tabletop scratch/records --suite records
python -m opsec_bench.baseline evidence/tabletop scratch/pairs
python -m opsec_bench.table_score scratch/pairs > scratch/baseline.json
python -m opsec_bench.run_physics scratch/drop
python -m opsec_bench.replay_data
python -m opsec_bench.challenge scratch/poster
```

The first and fifth commands fetch pinned public PDFs if absent. Running the full drop is optional. The poster uses saved poses so that numerical sensitivity cannot change the task. The final command requires a fresh directory and writes 62,370 individual files under `tiles/input`, one image under `scan/input` and a sibling `scratch/poster-private` scoring key. Add `--pdf your-sheet.pdf --seed 4321` for a new single upright A4 page. Pass the new key via `score --private scratch/poster-private`. Custom sheets are evaluated for placement and pixels, with no preset text targets.

### Train a small policy or try a chat model

```sh
python -m opsec_bench.mini scratch/pilot
python -m opsec_bench.router --export scratch/question.txt
printf 'ABCDEFGH\n' > scratch/answer.txt
python -m opsec_bench.router --answer scratch/answer.txt
```

The exported eight-square prompt and answer format work with text-only chat models. Replace the example reply with the model's output. The optional live client lists named zero-price OpenRouter chat routes with `python -m opsec_bench.router`. Set `OPENROUTER_API_KEY` outside the repository, then run `python -m opsec_bench.router --model "$MODEL" --output scratch/live.json`. The client checks prices, caps costs at zero and disables fallback. Only the small row task was tested live on OpenRouter. Full-page trials used coding agents with image access and local CPU tools.

**Keep evaluation blind.** The repository includes the answers. Give contestants only a copy of the designated observation files and instructions in a separate workspace. Use fresh templates, values, layouts and seeds for future comparisons.
