# City Scrapers Tutorial

A hands-on exercise for people new to [City Scrapers](https://city-scrapers.org/). You build two real spiders for one government agency, step by step, from reading the agency's website to the last test assertion. You use the same tools, structure and conventions as the City Scrapers repos.

By the end you'll be able to:

- analyze an agency's website and decide how to scrape it
- generate a spider with `scrapy genspider` and fill in every `Meeting` field
- scrape HTML with CSS selectors, and JSON from an API
- write tests against saved pages, the way every City Scrapers spider is tested
- handle failed requests and missing data with `errback`s and warnings
- report broken runs to Sentry with Scrapy signals

## Contents

- [What's in this repo](#whats-in-this-repo)
- [Setup](#setup)
- [The exercise](#the-exercise)
- [Everyday commands](#everyday-commands)
- [Troubleshooting](#troubleshooting)
- [Learn more](#learn-more)

## What's in this repo

Every spider scrapes the **Fulton-DeKalb Hospital Authority** (FDHA) in Atlanta. Its website shows the same meetings two ways, so you learn both common scraping patterns on the same data:

| Pattern | Source |
| --- | --- |
| CSS selectors on HTML | <https://thefdha.org/events/list/> |
| JSON from an API (GET request) | <https://thefdha.org/wp-json/tribe/events/v1/events> |

```
.
├── docs/                         the exercise, one guide per step
├── city_scrapers/
│   ├── settings/
│   │   ├── base.py               settings for local runs
│   │   └── prod.py               production settings, including Sentry
│   └── spiders/
│       ├── solutions/            reference solutions for every version
│       └── (your spiders go here)
├── tests/
│   ├── files/                    saved copies of the FDHA pages
│   ├── solutions/                tests for the reference solutions
│   └── (your tests go here)
├── Pipfile, Pipfile.lock         dependencies, pinned to the versions City Scrapers uses
├── pyproject.toml, .flake8       style settings for black, isort and flake8
└── .github/workflows/ci.yml      runs the style checks and tests on every push
```

You build each spider in three versions, each adding one concept to the last. The finished code for every version is in [`city_scrapers/spiders/solutions/`](city_scrapers/spiders/solutions/), with its tests in [`tests/solutions/`](tests/solutions/):

| Version | Adds | CSS solution | JSON solution |
| --- | --- | --- | --- |
| v1 | Parsing every `Meeting` field, with a test for each | [`atl_fdha_css_v1.py`](city_scrapers/spiders/solutions/atl_fdha_css_v1.py) | [`atl_fdha_json_v1.py`](city_scrapers/spiders/solutions/atl_fdha_json_v1.py) |
| v2 | Cleaning values, `errback`, warnings and defaults for missing data | [`atl_fdha_css_v2.py`](city_scrapers/spiders/solutions/atl_fdha_css_v2.py) | [`atl_fdha_json_v2.py`](city_scrapers/spiders/solutions/atl_fdha_json_v2.py) |
| v3 | `spider_closed` signal, one error per broken run sent to Sentry | [`atl_fdha_css_v3.py`](city_scrapers/spiders/solutions/atl_fdha_css_v3.py) | [`atl_fdha_json_v3.py`](city_scrapers/spiders/solutions/atl_fdha_json_v3.py) |

Use the solutions to check your work after each step, not as a starting point.

## Setup

### 1. Install the prerequisites

You need **git**, **Python 3.12** and **[Pipenv](https://pipenv.pypa.io/)**. City Scrapers uses Pipenv to give every contributor the exact same package versions.

**macOS** (with [Homebrew](https://brew.sh/)):

```shell
brew install git python@3.12 pipenv
```

**Linux** (Debian or Ubuntu):

```shell
sudo apt install git python3.12 python3.12-venv
python3.12 -m pip install --user pipenv
```

If your distribution doesn't offer Python 3.12, install it with [pyenv](https://github.com/pyenv/pyenv).

**Windows:** use [WSL](https://learn.microsoft.com/windows/wsl/install) and follow the Linux steps inside it. The commands in this tutorial are written for a Unix shell.

Check that everything is installed:

```shell
git --version
python3.12 --version
pipenv --version
```

### 2. Get the code

```shell
git clone https://github.com/<org>/city-scrapers-tutorial.git
cd city-scrapers-tutorial
```

Create a branch for your work, so your spiders stay separate from the tutorial itself:

```shell
git checkout -b <your-name>-tutorial
```

### 3. Install the dependencies

```shell
pipenv sync --dev
```

This creates a virtual environment and installs the exact versions in `Pipfile.lock`, including the development tools (pytest, black, isort, flake8, freezegun).

Use `pipenv sync`, not `pipenv install` or `pipenv update`. Those can upgrade packages past the versions City Scrapers is tested with. See [Troubleshooting](#troubleshooting).

### 4. Activate the environment

```shell
pipenv shell
```

Every command in this tutorial assumes the environment is active. Your prompt usually shows the project name when it is. Run `exit` to leave it. You can also prefix a single command with `pipenv run`, e.g. `pipenv run pytest`.

### 5. Check that it works

```shell
scrapy list
```

You should see the six solution spiders:

```
atl_fdha_css_v1
atl_fdha_css_v2
atl_fdha_css_v3
atl_fdha_json_v1
atl_fdha_json_v2
atl_fdha_json_v3
```

Then run the tests:

```shell
pytest
```

Every test should pass. These are the solution tests, run against the saved pages, so they don't need an internet connection.

### 6. Connect the meetings viewer

[Meetings viewer](https://github.com/msrezaie/meetings-viewer) is the app we use for QA of a spider's output. It shows a crawl's JSON as a table you can search, sort and filter by status, and it highlights possible duplicate meetings. Instead of opening JSON files, you send every crawl's output to the viewer and review it there.

This guide assumes you've already set up meetings viewer locally and can start it with `npm run dev`.

The viewer reads one file per spider from its `data/scrapers` directory. Your crawls run from this repo, so they need the **absolute path** to that directory. To find it, go to the directory and print its path:

```shell
cd <path-to-meetings-viewer>/data/scrapers
pwd
```

`pwd` prints something like `/Users/you/code/meetings-viewer/data/scrapers`. Save it in an environment variable, so you don't have to type it on every crawl:

```shell
export MEETINGS_VIEWER_DATA="/Users/you/code/meetings-viewer/data/scrapers"
```

An `export` only lasts for the current terminal. To set it in every new terminal, add the same line to your shell's startup file (`~/.zshrc` on macOS, `~/.bashrc` on most Linux systems), then open a new terminal. If you use WSL and meetings viewer lives on the Windows side, use its path as WSL sees it, e.g. `/mnt/c/Users/you/code/meetings-viewer/data/scrapers`.

Check it, then run a solution spider against the live site and send its output to the viewer:

```shell
echo "$MEETINGS_VIEWER_DATA"
cd <path-to-city-scrapers-tutorial>
scrapy crawl atl_fdha_css_v1 -O "$MEETINGS_VIEWER_DATA/atl_fdha_css_v1.json"
```

Start the viewer, from the meetings viewer directory, if it isn't running yet:

```shell
npm run dev
```

Then open <http://localhost:3000/scrapers/atl_fdha_css_v1>. You should see FDHA's upcoming meetings.

Two rules for every crawl you send to the viewer:

- **Name the file after the spider**: `<spider name>.json`. The file name becomes the spider's page in the viewer, `/scrapers/<spider name>`.
- **Use `-O`, not `-o`.** `-O` replaces the file on each run. `-o` adds to it, so you'd see every meeting more than once.

The viewer reads the files every time a page loads, so after a new crawl, refresh the page to see it.

### 7. Set up your editor (optional)

Point your editor at the Pipenv environment, so it finds the installed packages. To get its path:

```shell
pipenv --venv
```

In VS Code, run **Python: Select Interpreter** and choose the path printed above, followed by `/bin/python`. Turning on format-on-save with black saves you from most style check failures.

## The exercise

Work through the guides in order. Each one builds on the one before.

| Step | Guide | What you do |
| --- | --- | --- |
| 1 | [City Scrapers basics](docs/01-city-scrapers-basics.md) | Learn what a spider produces: the `Meeting` item, its fields, and what happens after you yield it |
| 2 | [Analyze the source](docs/02-analyze-the-source.md) | Go through FDHA's site with the checklist you'll use for every agency |
| 3 | [Build a CSS spider](docs/03-css-spider.md) | Build `atl_fdha_css` from `genspider` to the last test (v1) |
| 4 | [Build a JSON spider](docs/04-json-spider.md) | Build `atl_fdha_json` from the API (v1) |
| 5 | [Handle errors and warnings](docs/05-errors-and-warnings.md) | Add `errback`s, warnings, defaults and cleanup to both spiders (v2) |
| 6 | [Report problems to Sentry](docs/06-signals-and-sentry.md) | Send one error per broken run through Scrapy signals (v3) |

In steps 3 to 6, you write your own files:

```
city_scrapers/spiders/atl_fdha_css.py      tests/test_atl_fdha_css.py
city_scrapers/spiders/atl_fdha_json.py     tests/test_atl_fdha_json.py
```

Each step ends by comparing your file with the solution for that version:

```shell
diff city_scrapers/spiders/atl_fdha_css.py city_scrapers/spiders/solutions/atl_fdha_css_v1.py
```

## Everyday commands

| Command | What it does |
| --- | --- |
| `scrapy list` | Lists every spider in the project |
| `scrapy genspider <name> "<agency>" <url>` | Creates a spider, a test file and a saved page from the City Scrapers templates |
| `scrapy shell ./tests/files/<file>` | Opens a saved page in an interactive shell to try selectors |
| `scrapy shell "<url>"` | Same, for a live page |
| `scrapy fetch --nolog "<url>" > tests/files/<file>` | Saves a page the way the spider sees it |
| `scrapy crawl <name> -O "$MEETINGS_VIEWER_DATA/<name>.json"` | Runs a spider against the live site and sends its meetings to the meetings viewer |
| `scrapy validate <name>` | Runs a spider and checks every field against the `Meeting` schema |
| `pytest` | Runs every test |
| `pytest tests/test_atl_fdha_css.py` | Runs one test file |
| `pytest -k test_start` | Runs the tests whose names match |
| `isort . && black . && flake8 .` | Fixes import order and formatting, then lists remaining style problems |

CI runs `isort --check-only`, `black --check`, `flake8` and `pytest` on every push. Run them yourself before you push.

## Troubleshooting

**`pipenv: command not found`**
Pipenv's install folder isn't on your `PATH`. Run `python3.12 -m pipenv` instead, or add `~/.local/bin` to your `PATH`.

**Pipenv picks the wrong Python version**
Remove the environment and recreate it with 3.12:

```shell
pipenv --rm
pipenv sync --dev --python 3.12
```

**`ImportError: cannot import name '_setAcceptableProtocols'` or `cannot import name '_safe_chars'` when crawling**
A dependency was upgraded past what Scrapy 2.11.2 supports, usually by `pipenv install` or `pipenv update`. Go back to the locked versions:

```shell
git checkout Pipfile Pipfile.lock
pipenv sync --dev
```

**`No module named 'city_scrapers'` when setting `SCRAPY_SETTINGS_MODULE`**
Run from the repo root with `PYTHONPATH=.` in front of the command.

**`scrapy shell tests/files/atl_fdha.html` tries to download a URL**
Start local paths with `./`: `scrapy shell ./tests/files/atl_fdha.html`.

**My spider doesn't show up in the meetings viewer**
- Check that `echo "$MEETINGS_VIEWER_DATA"` prints the viewer's `data/scrapers` path in the terminal you crawled from. An `export` doesn't carry over to new terminals unless it's in your shell's startup file.
- Check that the file is named `<spider name>.json`.
- Refresh the viewer's page.

**The viewer shows every meeting twice**
The crawl used `-o`, which adds to the file. Run it again with `-O`, which replaces it.

**`scrapy genspider` fails**
It downloads the start URL, so it needs an internet connection. Check that you can open the URL in your browser.

**`SENTRY_DSN is not configured` followed by a `CloseSpider` traceback**
You ran with the production settings (`SCRAPY_SETTINGS_MODULE=city_scrapers.settings.prod`) without setting `SENTRY_DSN`. Use the default settings for local runs, or see [step 6](docs/06-signals-and-sentry.md#step-9-try-it-with-sentry-optional).

**Tests fail with a wrong `status`**
`status` depends on the date. Check that the test freezes it with `freeze_time("2026-11-01")` and that `parsed_items` is built between `freezer.start()` and `freezer.stop()`.

**My expected values don't match the guide**
Check that your saved page is the tutorial's copy (`cp tests/files/atl_fdha.html tests/files/atl_fdha_css.html`), not the one `genspider` downloaded.

## Learn more

For contributing to City Scrapers itself, see the main [`city-scrapers` CONTRIBUTING guide](https://github.com/City-Bureau/city-scrapers/blob/main/CONTRIBUTING.md) and the [City Scrapers development docs](https://city-scrapers.org/docs/development/).
