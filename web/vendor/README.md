# Third-party code

## compromise.js

| | |
|---|---|
| Purpose | Part-of-speech tagging for imperative detection |
| Version | 14.20.0 |
| License | MIT (see `compromise.LICENSE.txt`) |
| Source | npm package `compromise@14.20.0`, file `builds/compromise.js` |
| SHA-256 of `compromise.js` | `8de95eb9cf0759e896af0f30cc535a9a34dd5af726aa4ae76925df8633cfa974` |

The file is an unmodified copy and is loaded locally, not from a CDN. Before it was
added, the downloaded package matched npm's published SHA-512 hash. A text search of
this file found no `fetch`, `XMLHttpRequest`, `WebSocket`, `sendBeacon`, `eval`, or
`new Function` calls. This was a basic check, not a full security audit.

Version 14.20.0 was chosen instead of 14.21.0 because 14.21.0 was only three days
old on 2026-11-30.

Do not edit `compromise.js`. If the version changes, update this file, run
`npm test`, and rerun every evaluation, because tagging changes can affect results.
