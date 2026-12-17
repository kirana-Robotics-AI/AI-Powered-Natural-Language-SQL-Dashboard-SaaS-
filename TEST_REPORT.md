# P1-L1 verification

Verified eight tracked files and 36 commits in the clone. Python AST parsing succeeded for app.py, auth.py and main.py without importing them. Reviewed the tracked source and configuration. Historical users.db was read into memory for COUNT only.

A limited pattern check of historical Python changes outside venv found no matches for selected OpenAI and AWS key formats, private key headers, literal password assignments or literal credential URLs. This excludes binaries and is insufficient to certify a clean history. Old environment and bytecode files were tracked.

No application launch, dependency installation, automated runtime tests, external database calls, AI calls or Railway checks. No production security claims.

APP-01 · TypeScript and Vite passed. One FastAPI integration test passed outside sandbox with temporary data covering account boundaries, CSV, SQL controls, logout and disabled AI. Browser verified login and registration forms only. No live provider test.

APP-02 · Two API tests passed. Two valid CSVs around a rejected file joined successfully. TypeScript and Vite passed. File picker not browser-tested.

APP-03 · Three API tests passed including score, missing data, preview, lineage, isolation, metric SQL comparison and offsetting join losses. Vite and TypeScript passed. No browser workflow or load tests.

APP-04 · Build and four tests passed including legacy sample migration, blank workspace, user sales table and profile checks.

APP-05 · Five API tests passed including 25,000 rows, full sum 75,000, 1,000 columns and 500,000,001-byte declared length rejection. No 500 MB upload benchmark.
