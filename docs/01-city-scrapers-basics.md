# 1. City Scrapers basics

Before you write a spider, it helps to know what it produces and what happens to its output. This page takes about 10 minutes to read. There's no code to write yet.

## What City Scrapers does

Local government agencies (city councils, school boards, hospital authorities, transit boards) have to announce their public meetings. Each agency announces them in its own way: a calendar page, a PDF schedule, a meetings portal, a WordPress events plugin.

City Scrapers is a set of [Scrapy](https://docs.scrapy.org/) spiders, one per agency. Each spider reads the agency's website and turns every meeting it finds into the same standard format. People can then search all of those meetings in one place. City Bureau's Documenters, for example, use it to find meetings to attend and cover.

Every City Scrapers repo (`city-scrapers` for Chicago, `city-scrapers-det` for Detroit, and so on) has the same layout as this one, and spiders in every repo are built the same way.

## The pieces you'll use

| Piece | Where it comes from | What it does |
| --- | --- | --- |
| `scrapy` | Scrapy | Downloads pages and calls your spider with each response |
| `CityScrapersSpider` | `city_scrapers_core.spiders` | The base class for every spider. Adds `_get_status`, `_get_id`, and `_clean_title` |
| `Meeting` | `city_scrapers_core.items` | The item every spider yields, one per meeting |
| Constants | `city_scrapers_core.constants` | The allowed values for `classification` and `status` |
| `file_response` | `city_scrapers_core.utils` | Loads a saved page as a Scrapy response, for tests |
| Pipelines | `city_scrapers_core.pipelines` | Post-process every `Meeting` after your spider yields it |

## The `Meeting` item

Every spider yields `Meeting` items. A `Meeting` has these fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `title` | `str` | The name of the meeting, e.g. `Full Board of Trustees Meeting` |
| `description` | `str` | A description of this specific meeting. `""` if the site doesn't give one |
| `classification` | constant | The type of body that is meeting. One of the constants below |
| `start` | `datetime` | When the meeting starts, as a **naive** datetime in the agency's local time |
| `end` | `datetime` or `None` | When it ends. `None` if unknown |
| `all_day` | `bool` | `True` only for events that last all day |
| `closed_to_public` | `bool` | `True` when the public can't attend, e.g. a closed or executive session |
| `time_notes` | `str` | Anything the reader should know about the time, e.g. `"Check the agenda to confirm the time"` |
| `location` | `dict` | `{"name": "...", "address": "..."}` |
| `links` | `list` | Agendas, minutes, videos, event pages: `[{"title": "Agenda", "href": "https://..."}]` |
| `source` | `str` | The URL the meeting was scraped from |
| `status` | constant | Set with `self._get_status(meeting)` |
| `id` | `str` | Set with `self._get_id(meeting)` |

### classification

| Constant | Value |
| --- | --- |
| `ADVISORY_COMMITTEE` | `"Advisory Committee"` |
| `BOARD` | `"Board"` |
| `CITY_COUNCIL` | `"City Council"` |
| `COMMISSION` | `"Commission"` |
| `COMMITTEE` | `"Committee"` |
| `FORUM` | `"Forum"` |
| `POLICE_BEAT` | `"Police Beat"` |
| `NOT_CLASSIFIED` | `"Not classified"` |

Pick the one that describes the body holding the meeting. Use `NOT_CLASSIFIED` only when none fit.

### status

| Constant | Meaning |
| --- | --- |
| `CANCELLED` | The meeting was cancelled, postponed or rescheduled |
| `PASSED` | The start time is in the past |
| `TENTATIVE` | The meeting is in the future |
| `CONFIRMED` | Reserved, not set by `_get_status` |

You don't set `status` yourself. `self._get_status(meeting, text="...")` works it out. It returns `CANCELLED` if the title, description or the extra `text` contains "cancel", "rescheduled" or "postpone". Otherwise it compares `start` with the current time.

### id

`self._get_id(meeting)` builds a stable ID from the spider name, the start time and the title:

```
atl_fdha_css/202509111300/x/real_estate_asset_management_meeting
```

The same meeting gets the same ID every time the spider runs. That's how City Scrapers knows a meeting it saw yesterday is the same one it sees today.

## Why `start` is naive local time

`start` and `end` are `datetime` objects with no timezone (`tzinfo=None`), in the agency's local time. The spider's `timezone` attribute, e.g. `"America/New_York"`, records which timezone that is. Keeping times naive means you copy them as the agency wrote them, with no conversion that could shift a meeting by a few hours.

## What happens after you yield a `Meeting`

Items go through the pipelines in [`city_scrapers/settings/base.py`](../city_scrapers/settings/base.py). Locally, that's `MeetingPipeline`, which:

- cleans the title with `_clean_title`, removing words like "Cancelled"
- sets `end` to two hours after `start` when `end` is `None` or the same as `start`

That's why a spider can yield `end=None`, yet the crawl output has an end time. In production, [`settings/prod.py`](../city_scrapers/settings/prod.py) adds more pipelines that convert meetings to the Open Civic Data format and write them to storage.

## How a spider is tested

Spiders aren't tested against the live website, because live pages change and the tests would start failing for no reason. Instead:

1. Save a copy of the page in `tests/files/`.
2. In the test, load it with `file_response` and pass it to `spider.parse`.
3. Freeze the current date with `freezegun`, so `status` doesn't change as time passes.
4. Assert on each field of the parsed meetings.

You'll write tests like this in step 3.

Next: [2. Analyze the source](02-analyze-the-source.md)
