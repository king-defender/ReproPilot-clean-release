# Documentation-driven preview

From source.zip extract all files. Run from the extracted root with Python 3.12.

    python spec/run.py spec/requirements.md
    python -m pip install -r requirements.txt Pillow
    python -m playwright install chromium
    python spec/check.py
    python spec/run.py spec/requirements.md --run
    python spec/run.py spec/requirements.md --run --fixed --frames frames

Use only trusted synthetic offline HTML and dummy data. No isolation from local files. Reports include inputs. Keep private. Copy the Markdown example for each module. Use unique exact visible text for Click and accessible labels for Fill. Separate steps with spaced > and assertions with spaced =>. Show checks one visible status region. Selected checks the selected tab. Pages must signal delayed updates with aria-busy=true. Each row starts from a fresh page. Every executed row checks document overflow and uncaught page errors. The fixed switch passes ?fixed to each page, supported by the shelf example.

Export opaque PNG design frames at the exact viewport width by 720 pixels. Name each by page stem, Markdown line number and width, e.g. tabs-11-375.png for Saved on line 11. Update names after editing the document. Pixel differences require manual review due to fonts, rendering and content. Missing frames are reported only with --frames. No automatic Figma retrieval. No support yet for arbitrary prose, production sites or automatic journey reduction for these new checks.

Exit 0 means planning completed or requested checks passed. Inspect status before reporting results. Exit 1 indicates a failed check or process error, 2 indicates a planning gap or blocked case, 3 indicates outstanding visual review. Inspect all rows for simultaneous issues.

## Multi-module preview 0.15.0

Extract source.zip. Run from its root with Python 3.12 and Node.js 20 or newer.

    python spec/project.py
    python spec/test_project.py
    python spec/project.py --mode logic
    python spec/project.py --mode logic --fixed
    python spec/project.py --mode browser --fixed

The first logic run intentionally exits 1 for C1-3. The second should pass. Logic mode runs the bundled demo decision function only. Browser mode requires Playwright and Chromium as above.

Copy projects/demo into another folder for a trusted synthetic project. Edit product.md using the supported sentence patterns and unique IDs. Supply one valid result per module and valid examples in examples.csv. Map local HTML pages and buttons in project.toml. Optional [Login.labels] entries map field keys to accessible names. Use a visible status region for the result. Run python spec/project.py projects/another --mode browser. Add --visual to compare frames/C1-3-375.png and equivalent ID-width PNGs at 720px height. Test reports contain example values. Never use secrets or untrusted code. Review gaps and visual results independently. New rule types or other UI conventions require adapters.
