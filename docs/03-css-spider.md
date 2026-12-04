# 3. Build a CSS spider

In this step you build `atl_fdha_css`, a spider that reads FDHA's HTML events list with CSS selectors. You write each part of the spider and then the test that checks it, the same way you would for a real City Scrapers issue.

When you're done, your spider and tests match the reference solution in [`solutions/atl_fdha_css_v1.py`](../city_scrapers/spiders/solutions/atl_fdha_css_v1.py) and [`tests/solutions/test_atl_fdha_css_v1.py`](../tests/solutions/test_atl_fdha_css_v1.py). Try each step yourself before you look at the solution.

You need the project set up (see the [README](../README.md#setup)) and the virtual environment active (`pipenv shell`).

## Step 1: Generate the spider

City Scrapers adds its own `genspider` command to Scrapy. It creates a spider and a test file from a template, and saves the start URL's page for the tests:

```shell
scrapy genspider atl_fdha_css "Fulton-DeKalb Hospital Authority" https://thefdha.org/events/list/
```

The arguments are the spider's name, the agency's name and the URL to start from. This needs an internet connection. It creates three files:

| File | What it is |
| --- | --- |
| `city_scrapers/spiders/atl_fdha_css.py` | The spider, with a `_parse_*` method for each field |
| `tests/test_atl_fdha_css.py` | The test file, with a failing `test_tests` and commented-out examples |
| `tests/files/atl_fdha_css.html` | Today's copy of the start URL |

The page `genspider` just saved shows today's upcoming meetings, which won't match this guide. Replace it with the tutorial's saved copy (see [step 2, part 7](02-analyze-the-source.md#7-what-do-you-need-to-save-for-the-tests)):

```shell
cp tests/files/atl_fdha.html tests/files/atl_fdha_css.html
```

Open `city_scrapers/spiders/atl_fdha_css.py`. You'll change most of it in the next steps.

## Step 2: Fill in the spider's details

The top of the class describes the spider:

```python
class AtlFdhaCssSpider(CityScrapersSpider):
    name = "atl_fdha_css"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = ["https://thefdha.org/events/list/"]
```

| Attribute | Why it matters |
| --- | --- |
| `name` | How you run the spider (`scrapy crawl atl_fdha_css`) and the first part of every meeting `id`. The convention is `<area>_<agency>`, e.g. `atl_` for Atlanta-area agencies. It must match the file name |
| `agency` | The agency's official name, shown next to each meeting |
| `timezone` | The timezone of the times on the page. `genspider` defaults to `America/Chicago`, which is wrong for Atlanta. **Change it to `America/New_York`** |
| `start_urls` | The pages Scrapy downloads first. Each response goes to `parse` |

The class name `AtlFdhaCssSpider` is the `name` in CamelCase, plus `Spider`.

Check that Scrapy finds your spider:

```shell
scrapy list
```

`atl_fdha_css` should appear along with the six solution spiders.

## Step 3: Decide which fields to parse

The template calls a `_parse_*` method for every field. Go back to the [field table from your analysis](02-analyze-the-source.md#5-what-does-each-field-look-like) and sort the fields into two groups.

**Fields the page has, so you parse them:** `title`, `start`, `location`, `links`.

**Fields the page doesn't have, or that are the same for every meeting, so you set a fixed value:**

| Field | Value | Why |
| --- | --- | --- |
| `description` | `""` | The list has no description |
| `classification` | `BOARD` | Every FDHA meeting is the board or one of its committees |
| `end` | `None` | No end time is shown. The pipeline fills in start plus two hours |
| `all_day` | `False` | Meetings have start times. Only holidays are all day, and they're filtered out |
| `closed_to_public` | `False` | Nothing says a meeting is closed. The template leaves this field out, so add it |
| `time_notes` | `""` | Nothing to add |
| `source` | `response.url` | The page the meeting came from |

A fixed value is easier to read than a method that only returns a constant. Replace those method calls with the values, delete the methods they called, and delete the template's docstrings. The top of the file becomes:

```python
from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider


class AtlFdhaCssSpider(CityScrapersSpider):
    name = "atl_fdha_css"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = ["https://thefdha.org/events/list/"]

    def parse(self, response):
        for event in response.css(".meetings"):
            meeting = Meeting(
                title=self._parse_title(event),
                description="",
                classification=BOARD,
                start=self._parse_start(event),
                end=None,
                all_day=False,
                closed_to_public=False,
                time_notes="",
                location=self._parse_location(event),
                links=self._parse_links(event),
                source=response.url,
            )
            meeting["status"] = self._get_status(meeting)
            meeting["id"] = self._get_id(meeting)
            yield meeting
```

The template's loop variable is `item`. It's renamed to `event` here, which says what it is. Rename the argument in `_parse_title`, `_parse_start`, `_parse_location` and `_parse_links` too.

How `parse` works:

- Scrapy calls `parse` with each downloaded page as `response`.
- `parse` loops over each event on the page and yields one `Meeting` per event.
- `_get_status` and `_get_id` read the other fields, so they come last.

## Step 4: Select the events

`response.css(".meetings")` is the template's placeholder. Your selector has to match exactly one element per meeting, and nothing else. You can find it in the browser, in the Scrapy shell, or both (see [Two ways to explore a page](02-analyze-the-source.md#two-ways-to-explore-a-page)).

**In the browser:** open `tests/files/atl_fdha_css.html` in your browser, or the live page if you just want to look around. Turn on the element picker (`Ctrl+Shift+C`, or `Cmd+Shift+C` on macOS) and click a meeting's title. In the Elements panel, walk up the tree from the title's `<a>` until the highlighted area covers the whole meeting: title, date and venue. That's the `<article>`. Compare its classes with a holiday's `<article>`, and you'll find the one that tells them apart: `cat_public-notices`. Then press `Ctrl+F` (`Cmd+F`) in the Elements panel and type `article.cat_public-notices` to see how many elements match.

**In the Scrapy shell:** open the saved page and try a few options:

```shell
scrapy shell ./tests/files/atl_fdha_css.html
```

```python
>>> len(response.css("article"))
36
>>> len(response.css("article.cat_public-notices"))
31
```

All 36 events are `<article>` elements, including 5 holidays. Adding the category class `cat_public-notices` leaves only the 31 meetings. That's the filter from [step 2, part 4](02-analyze-the-source.md#4-which-events-are-meetings), written as a selector.

How to choose a selector:

- **Pick classes that describe what the element is**, like `cat_public-notices`, not classes that only control layout, like `tribe-common-g-row`. Layout classes change when the site is redesigned.
- **Avoid positions** such as `div:nth-child(3)`. They break as soon as something is added to the page.
- **Keep it as short as it can be while still matching the right elements.**

Change the loop to:

```python
        for event in response.css("article.cat_public-notices"):
```

## Step 5: Parse the title

**In the browser:** click the first meeting's title with the element picker. The Elements panel shows the `<a>` inside an `<h4>`. Notice it has a `title` attribute with the same text as the link. To compare the two in the Console:

```javascript
const event = document.querySelector("article.cat_public-notices")
event.querySelector("h4 a").textContent
event.querySelector("h4 a").getAttribute("title")
```

**In the Scrapy shell:** take the first meeting and look for its title:

```python
>>> event = response.css("article.cat_public-notices")[0]
>>> event.css("h4 a::text").get()
'\n\t\tReal Estate/Asset Management Meeting\t'
>>> event.css("h4 a::attr(title)").get()
'Real Estate/Asset Management Meeting'
```

- `::text` selects an element's text. Here it has tabs and newlines around it.
- `::attr(title)` selects the `title` attribute, which holds the same title with nothing extra.
- `.get()` returns the first match as a string, or `None` if nothing matched. `.getall()` returns every match as a list.

Use the attribute:

```python
    def _parse_title(self, event):
        return event.css("h4 a::attr(title)").get()
```

## Step 6: Parse the start time

**In the browser:** pick the date under a meeting's title. It's a `<span class="tribe-event-date-start">` inside a `<time>` element, and the `<time>` has a `datetime` attribute. Pick a few meetings from different years and compare the visible text with the attribute.

**In the Scrapy shell:** the visible date text sometimes leaves out the year:

```python
>>> [e.css(".tribe-event-date-start::text").get() for e in response.css("article.cat_public-notices")][::10]
['September 11, 2025 @ 1:00 pm', 'February 10 @ 10:15 am', 'June 11 @ 2:00 pm', 'November 18 @ 12:00 pm']
```

`February 10 @ 10:15 am` has no year, because the page drops it for events in the current year. Parse it alone and you'd get a guessed year. The `<time>` element in the header carries the full date in an attribute:

```python
>>> event.css("header time::attr(datetime)").get()
'2025-09-11'
>>> event.css(".tribe-event-date-start::text").get().split("@")[-1]
' 1:00 pm'
```

So take the **date** from the attribute and the **time** from the text after `@`, and parse them together with `dateutil`:

```python
>>> from dateutil.parser import parse
>>> parse("2025-09-11  1:00 pm")
datetime.datetime(2025, 9, 11, 13, 0)
```

`parse` returns a naive `datetime`, which is what `start` needs (see [step 1](01-city-scrapers-basics.md#why-start-is-naive-local-time)). Add the import at the top of the spider:

```python
from dateutil.parser import parse
```

and the method:

```python
    def _parse_start(self, event):
        date = event.css("header time::attr(datetime)").get()
        time = event.css(".tribe-event-date-start::text").get().split("@")[-1]
        return parse(f"{date} {time}")
```

If you used the shell, exit it with `exit()`.

## Step 7: Set up the test file

With `title` and `start` in place, the spider can run, so you can start testing it. Open `tests/test_atl_fdha_css.py`. Its top half loads the saved page and parses it once for all the tests. As generated, it looks like this, with today's date in `freeze_time`:

```python
test_response = file_response(
    join(dirname(__file__), "files", "atl_fdha_css.html"),
    url="https://thefdha.org/events/list/",
)
spider = AtlFdhaCssSpider()

freezer = freeze_time("2026-12-04")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]

freezer.stop()
```

After the changes below, it should look like this:

```python
test_response = file_response(
    join(dirname(__file__), "files", "atl_fdha_css.html"),
    url="https://thefdha.org/events/list/?tribe-bar-date=2025-09-01",
)
spider = AtlFdhaCssSpider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()
```

Make three changes:

| Change | Why |
| --- | --- |
| Set `url` to the URL the page was saved from | `source` is `response.url`, so the test should use the real URL of the saved page |
| Set the frozen date to `"2026-11-01"` | `status` depends on today's date. Freezing it makes the result the same every time the tests run. This date makes most saved meetings `passed` and the last two `tentative` |
| Add `parsed_item = parsed_items[0]` | Most tests check the first meeting. A name for it keeps them short |

Then delete `test_tests` and the commented-out examples. You'll write each test yourself.

The first test checks how many meetings were found. If the selector from step 4 is wrong, this test catches it:

```python
def test_count():
    assert len(parsed_items) == 31
```

Run it:

```shell
pytest tests/test_atl_fdha_css.py
```

## Step 8: Test the title and start

```python
def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"


def test_start():
    assert parsed_item["start"] == datetime(2025, 9, 11, 13, 0)
```

Write the expected value as a literal, copied from the page, not computed in the test. A test that reuses the spider's own logic would pass even when that logic is wrong.

Run `pytest tests/test_atl_fdha_css.py` after every step from here on.

## Step 9: Parse and test the location

Use the element picker on a meeting's venue. The name and address are two `<span>`s inside an `<address>`, each with its own class:

```python
    def _parse_location(self, event):
        name = event.css(".tribe-events-calendar-list__event-venue-title::text")
        address = event.css(".tribe-events-calendar-list__event-venue-address::text")
        return {"name": name.get().strip(), "address": address.get().strip()}
```

`.strip()` removes the whitespace around the text. The address still has a double comma and ends in `United States`, and this version keeps it as it is. [Step 5](05-errors-and-warnings.md) cleans it up.

```python
def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor,, Atlanta, GA, United States",
    }
```

## Step 10: Parse and test the links

The list page has no agendas or minutes, but each event has its own page. Link to it, so readers can check for details:

```python
    def _parse_links(self, event):
        return [{"title": "Event details", "href": event.css("h4 a::attr(href)").get()}]
```

`links` is always a list of `{"title": ..., "href": ...}` dicts, even when there's only one link.

```python
def test_links():
    assert parsed_item["links"] == [
        {
            "title": "Event details",
            "href": "https://thefdha.org/event/real-estate-asset-management-meeting-0925/",  # noqa
        }
    ]
```

`# noqa` tells flake8 to allow this line to be longer than 88 characters. Use it only for long URLs.

## Step 11: Test the fixed fields

Fixed values need tests too. They document what the spider promises, and they catch it if someone changes a value by accident.

```python
def test_description():
    assert parsed_item["description"] == ""


def test_end():
    assert parsed_item["end"] is None


def test_time_notes():
    assert parsed_item["time_notes"] == ""


def test_classification():
    assert parsed_item["classification"] == BOARD


@pytest.mark.parametrize("item", parsed_items)
def test_all_day(item):
    assert item["all_day"] is False


@pytest.mark.parametrize("item", parsed_items)
def test_closed_to_public(item):
    assert item["closed_to_public"] is False
```

`@pytest.mark.parametrize("item", parsed_items)` runs the test once for every meeting. Use it for anything that should be true of all meetings, not just the first.

Add `BOARD` to the constants import at the top of the test file.

## Step 12: Test source, status and id

```python
def test_source():
    assert (
        parsed_item["source"]
        == "https://thefdha.org/events/list/?tribe-bar-date=2025-09-01"
    )


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_id():
    assert (
        parsed_item["id"]
        == "atl_fdha_css/202509111300/x/real_estate_asset_management_meeting"
    )
```

- `test_status` checks both outcomes. With the date frozen at 2026-11-01, the first meeting (September 2025) has passed, and the last (November 18, 2026) is still ahead.
- `test_id` shows the ID format: spider name, start time as `YYYYMMDDHHMM`, `x` (no agency-provided ID), and the title in lowercase with underscores.

Update the constants import to `from city_scrapers_core.constants import BOARD, PASSED, TENTATIVE`, then run the whole file. Every test should pass.

## Step 13: Run it against the live site

The tests prove the spider works on the saved page. Now run it against the real one, and send the output to the meetings viewer (see [Connect the meetings viewer](../README.md#6-connect-the-meetings-viewer) in the README):

```shell
scrapy crawl atl_fdha_css -O "$MEETINGS_VIEWER_DATA/atl_fdha_css.json"
```

`-O` writes the meetings to `atl_fdha_css.json` in the viewer's `data/scrapers` directory, replacing the file if it exists. Open <http://localhost:3000/scrapers/atl_fdha_css> and review the output the way a reviewer would:

- **Count and status:** only upcoming meetings appear, all `tentative`, because `/events/list/` shows only upcoming events. Compare the count with the live page in your browser.
- **Titles:** no holidays, and no stray whitespace or HTML entities.
- **Start and end:** times match the live page. `end` is two hours after `start`, even though the spider sets `None`. `MeetingPipeline` fills it in (see [step 1](01-city-scrapers-basics.md#what-happens-after-you-yield-a-meeting)).
- **Location and links:** open a meeting's details, check the address, and follow the event link.
- **Duplicates:** the viewer highlights meetings that look like duplicates. There shouldn't be any.

Anything that looks wrong here is a bug the tests missed. Add a test for it, then fix it.

The log also shows a `ScrapyDeprecationWarning` about `REQUEST_FINGERPRINTER_IMPLEMENTATION`. It comes from the project settings that every City Scrapers repo shares, and you can ignore it.

Then run the check CI runs on pull requests:

```shell
scrapy validate atl_fdha_css
```

It crawls the live site and reports what percentage of meetings pass each field's schema check, e.g. `title: 100%`. Anything under 100% means some meetings have a value of the wrong type or a value that isn't allowed.

## Step 14: Clean up and compare

Run the same style checks as CI:

```shell
isort .
black .
flake8 .
```

`isort` and `black` fix what they can. `flake8` lists what's left for you to fix.

Compare your spider with the reference solution:

```shell
diff city_scrapers/spiders/atl_fdha_css.py city_scrapers/spiders/solutions/atl_fdha_css_v1.py
```

Only the `name` and the class name should differ. If anything else does, work out why. Both versions might be fine, or one might have a bug the tests don't catch.

## What you've built

A spider that finds meetings with a CSS selector, reads each field from the HTML, and has a test for every field.

It still has gaps, and [step 5](05-errors-and-warnings.md) fills them:

- The address is messy.
- If an element is missing, `.get()` returns `None`, and `.strip()` or `.split()` on `None` crashes the spider.
- If the site is down or changes its layout, the spider finds nothing and says nothing.

Commit your work:

```shell
git add city_scrapers/spiders/atl_fdha_css.py tests/test_atl_fdha_css.py tests/files/atl_fdha_css.html
git commit -m "Add atl_fdha_css spider"
```

Next: [4. Build a JSON spider](04-json-spider.md)
