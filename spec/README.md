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

## Private 0.16.0

Under a mapped heading in product.md, bullets may omit IDs. For example

    # Login
    - If Email is empty, display "Email required".
    - On success, display "Signed in".

IDs derive from module and sentence text. Edits can invalidate references. Keep explicit IDs for stable journeys. Reports include original text, normalized rule and per-module counts. Unsupported lines create gaps. This is a limited grammar.

Run python spec/journey.py --fixed for the two-page demo. Without --fixed the member journey intentionally fails at 10 items. Each journeys.md line names a journey, a starting case and a destination case, then the expected destination status in quotes. Copy IDs from the plan. The final case supplies fields, with its original expected result overridden by the journey. Map next_link, next_query and next_fixed_query on each departing module in project.toml. The fixture link handles propagation of fixed mode. Chromium sessionStorage simulates membership only. Each journey starts fresh. No visual comparison in this command. Inspect gaps and step_counts alongside journey totals.
Set next_query and next_fixed_query on the starting module to the exact destination query without the question mark. Use empty strings for no query.

## Regression preview 0.17.0

Use trusted, static synthetic packs with product.md and journeys.md. From the extracted root, plan first. Choose a fresh output filename outside both folders. The HTML includes source text, expected results and actual messages. Keep it private.

    python spec/regression.py --fixed --html plan.html
    python spec/regression.py --fixed --execute --html full.html

For a focused check, keep an unchanged copy of the fixture directory. Edit an existing mapped HTML page in the working copy. Run both commands with the same runner, flags and environment.

    python spec/regression.py projects/working --baseline projects/original --fixed --execute --html focused.html
    python spec/regression.py projects/working --fixed --execute --html verification.html

The comparison reads all files in both directories. Scope narrows only for edits to mapped root HTML pages. All journeys run. Unchanged standalone modules are marked skipped. Assume independent pages. Use a full run whenever pages share state, embed one another or reference dependencies outside the pack. Selection cannot detect changes outside those directories, including changes to the runner. No browser runs without --execute. A planning exit of 0 only means planning succeeded. Exit 1 indicates failed checks and 2 indicates gaps or blocked checks. Inspect all statuses. Add --visual to include local frame comparisons.

## Requirement and design traceability 0.18.0

Use one mapped module per Markdown heading (levels 1–6) in product.md. Each new heading changes the module. Numbered lists and bullets are optional. Use one supported sentence per line. For example

    ## Checkout
    1. C1: If Quantity is outside 1 to 10 inclusive, show "Quantity out of range".
    2. C2: If Delivery is selected and Address is blank, show "Address required".
    3. C3: When the form is submitted successfully, then show "Order ready".

Keep exactly one valid result per module. Check the report for unmapped lines and unsupported wording. Mapped means a case was generated. Traceability excludes headings from requirement counts.

    python spec/regression.py --visual --html inventory.html
    python spec/regression.py --execute --fixed --visual --html reviewed.html

Place exported opaque PNGs in the pack's frames directory using the exact case and width shown in the plan, such as frames/C3-1-375.png. Use 375 × 720 for that example, with the form submitted and result visible. No links are fetched. Use Pillow for execution. A planned frame only means the file exists. Extra top-level .png files are flagged. Skipped rows have no comparison. Standalone and journey checks use separate reference paths. Compare on the same browser, operating system and fonts. Any changed RGB pixel requires review, including potential rendering noise. A match alone does not establish design approval. Exit 3 signals outstanding visual work when neither failures nor execution or planning gaps take precedence. Check every status regardless of the exit code.

## Spreadsheet exports and visual diagnostics 0.19.0

Use either product.md or product.csv in a trusted pack. For CSV, export as UTF-8 with the exact header below. Include one requirement per physical line. A blank ID generates a key from the module and sentence. Keep explicit IDs for journey references. All other pack files and sentence patterns stay the same.

    module,id,requirement
    Login,L1,"When Email is blank, then show ""Email required""."
    Login,L5,"When the form is submitted successfully, then show ""Signed in""."

These example rows illustrate quoting. Retain all requirements referenced by journeys.md. Product line numbers include the header. The regression plan lists unresolved lines and the selected source file.

A pixel mismatch includes a bounding rectangle in image pixels. Left and top are included. Right and bottom are excluded. The synthetic demo uses square text inputs to reduce variation seen with rounded corners on Linux Chromium. Refresh only trusted synthetic references when adopting this fixture change. Existing design exports still require review.

## Journey screenshots 0.20.0

Use spec/regression.py --visual to inventory standalone cases and every step of each journey. Add --execute for local browser comparison. The first frame is checked after submission and before following the link. A failed prerequisite blocks all later steps. A visual difference alone leaves functional execution intact.

Place journey references under frames/journeys. For example, Member-2-C1-3-375.png means the Member journey, step 2, case C1-3, width 375. Use the planned path shown in the evidence column. Keep the correct role and preceding state. The standalone reference for the same case cannot substitute for a journey reference. Extra PNGs in either reference directory create planning gaps. Each journey counts once toward functional totals and contributes one visual status per step.

### Multiple product documents

Instead of a root product file, place UTF-8 files such as documents/login.md and documents/orders.csv together in a flat documents directory. Each Markdown file starts with its own module heading. Use the same CSV header in each CSV. Keep examples, journeys and project configuration at the pack root. IDs are unique across files. Reports include relative paths and physical line numbers.

In directory mode duplicate IDs and differing quoted rules with the same normalized condition prefix stop planning. Numeric bounds are compared for the same field and range type. This heuristic can flag unrelated prose or miss semantic conflicts. Review gaps manually. Unsupported lines can coexist with runnable cases.
Focused visual checks keep unchanged standalone pages in the skipped count. Only selected standalone references and all journey steps contribute to the visual exit status.

### Session checks for journeys

In the starting module in project.toml, set both optional fields together.

    session_key = "demoRole"
    session_values = { L5-1 = "member", L4-1 = "guest" }

Map every starting case used by a journey. Missing mappings create planning gaps. The browser compares the synthetic sessionStorage value after each configured submission and again on arrival before the next submission. A mismatch fails the journey and blocks the next action even if the fallback message looks correct. Reports record the comparison as a boolean. Use dummy values only. Omit both fields for journeys without state checks. Run python spec/check_session.py for the two-role fault controls.

### Three-module booking example

Run from the source root with new filenames for the reports.

    python spec/regression.py projects/booking --execute --html seat.html
    python spec/regression.py projects/booking --execute --fixed --html ticket.html

The line in projects/booking/journeys.md reads

    Trip: Route-1 > Seat-1 > Ticket-1 => "Ticket issued"

Each intermediate case keeps its own expected message. The quoted text applies to the final step. Each transition follows the configured link, checks its destination and query, and verifies any configured synthetic session value. Adjacent modules must differ. The booking pack uses one outgoing link per module.

Standalone checks succeed even when Seat fails after Route selection. The broken run should exit 1 and block ticket submission at four widths. The repaired run should exit 0. Visual comparisons require separate references. Missing references remain explicitly marked.
