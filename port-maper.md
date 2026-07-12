 Portfolio Builder for Weird Builders  "PORT-MAPER"

### One-line Pitch

A tool that turns chaotic repo folders and local project artifacts into a credible technical portfolio with case studies, screenshots, and evidence-backed project cards.

### Why This Matters

Many self-taught builders have the same issue: lots of real work, poor packaging. This tool turns raw work into a usable portfolio without pretending everything is polished.

### Example Command Shape

```bash
weird-portfolio scan ~/Desktop
weird-portfolio scan-github breakingcircuits1337
weird-portfolio rank --criteria security,ai,infra,originality
weird-portfolio build-site --out ./portfolio-site
```

### Core Features

- scan local folders and GitHub repos
- detect project type
- extract README, screenshots, docs, tests
- classify original/fork/private/public
- generate project cards
- create case studies
- preserve private/public separation
- build static site

### Output

```text
portfolio-site/
  index.html
  projects/
    proofpacket.html
    circuit-shark.html
    wazoo.html
  assets/
  data/projects.json
```

### Why It Fits

BC has many unusual projects. This would help turn them into a readable public story, grant evidence, or client-facing credibility asset.

## Build Detail Cards

### 10. Portfolio Builder Build Card

Purpose: turn chaotic repos/folders into a credible portfolio site and project evidence map.

Recommended stack:

- Python 3.11+ scanner
- static site generator via Jinja2
- optional GitHub API
- no destructive file operations

Initial repository layout:

```text
weird-portfolio/
  pyproject.toml
  README.md
  weird_portfolio/
    cli.py
    scan_local.py
    scan_github.py
    classify.py
    score.py
    render_site.py
    privacy.py
  templates/
    index.html.j2
    project.html.j2
    project-card.md.j2
  tests/
    test_classify.py
    test_privacy.py
```

First commands:

```bash
weird-portfolio scan-github breakingcircuits1337 --out github-projects.json
weird-portfolio scan-local ~/Desktop --out local-projects.json
weird-portfolio rank github-projects.json --out ranked.json
weird-portfolio build-site ranked.json --out portfolio-site
```
