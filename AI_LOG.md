# AI interaction log

These entries summarize decisions and corrections made with Codex during the build.

| # | Prompt or interaction | Outcome |
| --- | --- | --- |
| 1 | Build the attached assignment, keep the scope small, and make the UI easy to use. | Used one upload page and one shared display, backed by a single Flask process and one SQLite file. |
| 2 | Work out how a returning visitor can safely find their photos. | Used the same name plus a randomly generated code. Verified that two visitors with the same name have separate histories. |
| 3 | Review the first queue schema before connecting the display. | **AI mistake:** The draft used a plain SQLite row ID for slideshow jobs. Reviewing what happens after an empty queue surfaced that an old ID could be reused. Changed slideshow IDs to use `AUTOINCREMENT` and added a test that checks expired URLs stay expired after a fresh upload. |
| 4 | Check privacy and validation at the upload boundary. | Required consent, decoded the actual file content, set request limits, and re-encoded photos without original metadata. Tested rejection, rotation, and metadata removal. |
| 5 | Check the first layout at a phone width. | **AI mistake:** The first layout put the returning-visitor instructions above the form. The 375 px preview showed that this pushed the upload action farther down. Moved those instructions next to the return-code field and gave the file picker a short accessible label. |
| 6 | Verify concurrent uploads and returning visits in a repeatable test. | Added tests that submit two concurrent batches, reopen the database, and verify replay only includes the matching visitor’s photos. |
| 7 | Review MomentVault for feature ideas and give the site a neo-brutalist style. | Used the reference's preview and privacy controls as interaction ideas. Built original upload previews and removal controls around the existing name and code. Gave Photo Wall a warm paper palette, bold type, and hard-edged controls. |
