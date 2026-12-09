# Wiki ingest log

Append-only record of research sources filed into this wiki. Do not use this
file as a chat archive. Add a new heading for each source; never edit or
delete earlier headings.

Format:

    ## [YYYY-MM-DD] ingest | <url> | sha256:<64-hex> | artifacts/<article-slug>/<file> | <article-slug>
    ## [YYYY-MM-DD] fetch-failed | <url> | <reason> | <article-slug>

The date is the access or save date. The article slug is the published title
slug, which matches the artifact folder name.
