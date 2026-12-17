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
