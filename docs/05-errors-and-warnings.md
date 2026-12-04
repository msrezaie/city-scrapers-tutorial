# 5. Handle errors and warnings

Your spiders work on today's page. Spiders run every day for years, and over that time the agency's site will go down, change its layout, and post an event with a missing time. This step makes both spiders cope with that: skip what they can't parse, log what went wrong, and keep going.

You'll change your own `atl_fdha_css.py` and `atl_fdha_json.py`. When you're done, they match the v2 solutions:

- [`solutions/atl_fdha_css_v2.py`](../city_scrapers/spiders/solutions/atl_fdha_css_v2.py), tested by [`tests/solutions/test_atl_fdha_css_v2.py`](../tests/solutions/test_atl_fdha_css_v2.py)
- [`solutions/atl_fdha_json_v2.py`](../city_scrapers/spiders/solutions/atl_fdha_json_v2.py), tested by [`tests/solutions/test_atl_fdha_json_v2.py`](../tests/solutions/test_atl_fdha_json_v2.py)

To see everything this step adds at once:

```shell
diff city_scrapers/spiders/solutions/atl_fdha_css_v1.py city_scrapers/spiders/solutions/atl_fdha_css_v2.py
```

## What can go wrong

| Problem | What v1 does | What v2 does |
| --- | --- | --- |
| The request fails (404, 500, timeout) | Scrapy logs it, and the spider never finds out | An `errback` logs a warning |
| The page loads but has no events | Yields nothing, silently | Logs a warning |
| An event has no start time | Crashes on `None.split()` | Logs a warning and skips the event |
| An event has no venue | Crashes on `None.strip()` | Logs a warning and uses `TBD` |
| Values are messy | Kept as they are | Cleaned |

Two rules come from this table:

- **If a meeting can't be placed in time, skip it.** A meeting without a start isn't useful, and `_get_id` needs one.
- **If anything else is missing, use a sensible default.** A meeting with an unknown location is still worth listing.

Either way, **log a warning**, so someone can find the problem later. `self.logger` is a logger named after the spider, and its messages appear in the crawl output:

```
[atl_fdha_css] WARNING: No start time found: 'January 1'
```

---

# Part A: the CSS spider

## Step 1: Add an errback

When a request fails, Scrapy calls the request's `errback` instead of its `callback` (`parse`). With only `start_urls`, you can't set one, so define `start_requests` and create the requests yourself:

```python
from scrapy import Request
```

```python
    def start_requests(self):
        for url in self.start_urls:
            yield Request(url, callback=self.parse, errback=self.handle_error)

    def handle_error(self, failure):
        self.logger.warning(
            f"Request failed: {failure.request.url} ({failure.value!r})"
        )
```

- `start_requests` is what Scrapy calls to get the first requests. The default version makes a plain `Request` for each URL in `start_urls`. This one adds `errback=`.
- `failure` is a Twisted `Failure`. `failure.request` is the request that failed, and `failure.value` is the exception, e.g. `HttpError` for a 404.

Test it. Add these imports to `tests/test_atl_fdha_css.py`:

```python
import logging

from scrapy import Request
from twisted.python.failure import Failure
```

and these tests:

```python
def test_start_requests_have_errback():
    requests = list(spider.start_requests())
    assert len(requests) == 1
    assert requests[0].errback == spider.handle_error


def test_handle_error_logs_warning(caplog):
    failure = Failure(Exception("503 Service Unavailable"))
    failure.request = Request(spider.start_urls[0])
    with caplog.at_level(logging.WARNING):
        spider.handle_error(failure)
    assert f"Request failed: {spider.start_urls[0]}" in caplog.text
```

- The second test builds the `Failure` Scrapy would pass, then calls the `errback` directly. You don't need a real failing server.
- `caplog` is a pytest fixture that captures log messages. `caplog.at_level(logging.WARNING)` captures warnings and above, and `caplog.text` is everything captured.

## Step 2: Warn when there are no events

```python
    def parse(self, response):
        events = response.css("article.cat_public-notices")
        if not events:
            self.logger.warning(f"No events found at {response.url}")

        for event in events:
            ...
```

If the site changes its HTML, the selector matches nothing and the spider yields nothing, which looks the same as a quiet month. The warning tells them apart.

To test this, you need a page with no events. Write a tiny one in the test file instead of saving another file. Import `HtmlResponse`:

```python
from scrapy.http import HtmlResponse
```

and add this helper below `freezer.stop()`:

```python
def html_response(body):
    return HtmlResponse(
        url=test_response.url, body=body.encode("utf-8"), encoding="utf-8"
    )
```

and the test:

```python
def test_no_events_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(html_response("<html></html>")))
    assert items == []
    assert "No events found" in caplog.text
```

## Step 3: Skip events you can't place in time

Make the title and start safe when elements are missing, and have `parse` skip events without them.

`.get(default="")` returns `""` instead of `None` when nothing matches, so string methods don't crash:

```python
    def _parse_title(self, event):
        title = event.css("h4 a::attr(title)").get(default="")
        return " ".join(title.split())
```

`" ".join(title.split())` also collapses any run of whitespace into a single space.

`_parse_start` returns `None` when it can't find a time, and logs why:

```python
from dateutil.parser import ParserError, parse
```

```python
    def _parse_start(self, event):
        date = event.css("header time::attr(datetime)").get()
        text = event.css(".tribe-event-date-start::text").get(default="")
        if not date or "@" not in text:
            self.logger.warning(f"No start time found: {text!r}")
            return None

        try:
            return parse(f"{date} {text.split('@')[-1]}")
        except ParserError:
            self.logger.warning(f"Could not parse start time: {text!r}")
            return None
```

- No `@` means no time. On FDHA that's an all-day event, which shouldn't be among the meetings.
- `ParserError` is what `dateutil` raises for text it can't read. Catch only that, not every `Exception`. A bug in your own code should still fail loudly.

The warnings need the event's URL, so give it its own method and use it in `_parse_links` too:

```python
    def _parse_links(self, event):
        return [{"title": "Event details", "href": self._parse_url(event)}]

    def _parse_url(self, event):
        return event.css("h4 a::attr(href)").get()
```

Then skip incomplete events at the top of the loop, and pass the values you've already parsed into `Meeting`:

```python
        for event in events:
            title = self._parse_title(event)
            start = self._parse_start(event)
            if not title or not start:
                self.logger.warning(f"Skipping event {self._parse_url(event)}")
                continue

            meeting = Meeting(
                title=title,
                description="",
                classification=BOARD,
                start=start,
                ...
```

Test it with an event whose date has no time:

```python
def test_missing_time_skips_event(caplog):
    body = """
    <article class="cat_public-notices">
      <header>
        <h4><a href="https://thefdha.org/event/a/" title="Board Meeting">x</a></h4>
        <time datetime="2026-01-01">
          <span class="tribe-event-date-start">January 1</span>
        </time>
      </header>
    </article>
    """
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(html_response(body)))
    assert items == []
    assert "No start time found" in caplog.text
    assert "Skipping event https://thefdha.org/event/a/" in caplog.text
```

The HTML only needs the elements your selectors read. Leaving out everything else keeps the test focused on the one case it checks.

## Step 4: Fall back to TBD and clean the address

When the venue is missing, use the City Scrapers convention for an unknown location. Add it as a class attribute, under `start_urls`:

```python
    tbd_location = {"name": "TBD", "address": ""}
```

```python
import re
```

```python
    def _parse_location(self, event):
        name = event.css(".tribe-events-calendar-list__event-venue-title::text")
        address = event.css(".tribe-events-calendar-list__event-venue-address::text")
        if not name.get() or not address.get():
            self.logger.warning(f"No location found: {self._parse_url(event)}")
            return self.tbd_location

        return {
            "name": name.get().strip(),
            "address": self._clean_address(address.get()),
        }

    def _clean_address(self, address):
        address = re.sub(r"\s*,[\s,]*", ", ", address.strip())
        return re.sub(r", United States$", "", address)
```

- `\s*,[\s,]*` matches a comma along with any spaces and extra commas around it, and replaces the whole run with `", "`. That turns `2nd Floor,, Atlanta` into `2nd Floor, Atlanta`.
- `, United States` is dropped, because every agency in a City Scrapers repo is in the US.

The expected address changes, so update `test_location`:

```python
        "address": "145 Edgewood Ave., 2nd Floor, Atlanta, GA",
```

## Step 5: Detect closed sessions

v1 set `closed_to_public=False` because nothing on FDHA's page says otherwise. Boards do sometimes hold closed or executive sessions, though, and the spider should catch it if one is posted. Look for that wording in the title and the event's description:

```python
    closed_re = re.compile(
        r"executive session|closed session|closed to the public", re.I
    )
```

```python
    def _parse_closed_to_public(self, event):
        title = self._parse_title(event)
        description = " ".join(
            event.css(".tribe-events-calendar-list__event-description ::text").getall()
        )
        return bool(self.closed_re.search(f"{title} {description}"))
```

- `re.compile` once, as a class attribute, so the pattern isn't rebuilt for every event. `re.I` makes it case-insensitive.
- `::text` after a space (` ::text`) selects the text of the element **and everything inside it**. Without the space, you'd only get text directly inside the `<div>`, not inside its `<p>`.

Put the method between `_clean_address` and `_parse_links`, so your file lines up with the solution when you compare them. In `parse`, use `closed_to_public=self._parse_closed_to_public(event)`.

No saved meeting is closed, so `test_closed_to_public` still expects `False` for every meeting. Add a test for the `True` case:

```python
def test_closed_session_is_closed_to_public():
    body = """
    <article class="cat_public-notices">
      <header>
        <h4><a href="https://thefdha.org/event/a/" title="Board Meeting">x</a></h4>
      </header>
      <div class="tribe-events-calendar-list__event-description">
        <p>The Board will meet in Executive Session.</p>
      </div>
    </article>
    """
    event = html_response(body).css("article")[0]
    assert spider._parse_closed_to_public(event) is True
```

This test calls `_parse_closed_to_public` directly instead of going through `parse`. The made-up event has no start time, so `parse` would skip it.

## Step 6: Check part A

The solutions order methods the way `parse` uses them: `start_requests`, `handle_error`, `parse`, then the `_parse_*` helpers. If yours are in a different order, the diff shows the same code in two places. That's fine, but matching the order makes real differences easier to spot.

```shell
pytest tests/test_atl_fdha_css.py
diff city_scrapers/spiders/atl_fdha_css.py city_scrapers/spiders/solutions/atl_fdha_css_v2.py
```

Send a crawl to the meetings viewer and compare it with your v1 output in <http://localhost:3000/scrapers/atl_fdha_css>. The addresses should now read `145 Edgewood Ave., 2nd Floor, Atlanta, GA`:

```shell
scrapy crawl atl_fdha_css -O "$MEETINGS_VIEWER_DATA/atl_fdha_css.json"
```

Refresh the viewer's page after the crawl.

To see the errback fire, temporarily change `start_urls` to a page that doesn't exist, such as `https://thefdha.org/nope/`, and run `scrapy crawl atl_fdha_css`. You'll see a `Request failed` warning and no crash. Change it back afterwards.

---

# Part B: the JSON spider

The ideas are the same as in part A. The details differ where the source differs.

## Step 7: Add the errback and its tests

Add `start_requests`, `handle_error` and the two tests from [step 1](#step-1-add-an-errback) exactly as in part A. The test file imports `TextResponse` instead of `HtmlResponse`, plus `json`:

```python
import json
import logging

from scrapy import Request
from scrapy.http import TextResponse
from twisted.python.failure import Failure
```

And the helper:

```python
def json_response(body):
    return TextResponse(
        url=test_response.url, body=body.encode("utf-8"), encoding="utf-8"
    )
```

## Step 8: Handle responses that aren't JSON, or have no events

An API can answer with an HTML error page, even with status 200. `response.json()` then raises a `ValueError`:

```python
    def parse(self, response):
        try:
            events = response.json().get("events", [])
        except ValueError:
            self.logger.warning(f"Response is not valid JSON: {response.url}")
            return

        if not events:
            self.logger.warning(f"No events found at {response.url}")

        for event in events:
            ...
```

`.get("events", [])` returns an empty list if the key is missing, so a changed response shape gets a warning instead of a `KeyError`.

```python
def test_invalid_json_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response("<html>Not JSON</html>")))
    assert items == []
    assert "Response is not valid JSON" in caplog.text


def test_no_events_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response('{"events": []}')))
    assert items == []
    assert "No events found" in caplog.text
```

## Step 9: Decode the title, and parse start and end safely

```python
import html
```

```python
    def _parse_title(self, event):
        title = html.unescape(event.get("title", ""))
        return " ".join(title.split())
```

`html.unescape` turns `&#8211;` into `–`. `event.get("title", "")` uses `""` when the key is missing, the dict version of `.get(default="")`.

Both `start_date` and `end_date` need the same parsing, so replace `_parse_start` with a method that parses any date value and returns `None` on failure. Keep the format as a class attribute:

```python
    date_format = "%Y-%m-%d %H:%M:%S"
```

```python
    def _parse_datetime(self, value):
        try:
            return datetime.strptime(value, self.date_format)
        except (TypeError, ValueError):
            self.logger.warning(f"Could not parse date: {value!r}")
            return None
```

`strptime` raises `TypeError` for `None` and `ValueError` for a string in the wrong format.

FDHA sets `end_date` equal to `start_date` when there's no real end time. Only use it when it's later than the start:

```python
    def _parse_end(self, event, start):
        end = self._parse_datetime(event.get("end_date"))
        if end and end > start:
            return end
        return None
```

The loop now skips events without a title or start, as in part A, and fills in `end` and `all_day` from the event:

```python
        for event in events:
            title = self._parse_title(event)
            start = self._parse_datetime(event.get("start_date"))
            if not title or not start:
                self.logger.warning(f"Skipping event {event.get('url')}")
                continue

            meeting = Meeting(
                title=title,
                description="",
                classification=BOARD,
                start=start,
                end=self._parse_end(event, start),
                all_day=event.get("all_day", False),
                ...
```

Tests. Add a helper to find a meeting by its start time:

```python
def find_item(start):
    return next(item for item in parsed_items if item["start"] == start)
```

Extend `test_title` and `test_end` to check the cases that changed, and add a test for the skip:

```python
def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"
    assert (
        find_item(datetime(2025, 11, 18, 12, 0))["title"]
        == "CIP – Community Innovation Project"
    )


def test_end():
    assert parsed_item["end"] is None
    assert find_item(datetime(2026, 8, 17, 9, 0))["end"] == datetime(2026, 8, 17, 10)


def test_missing_start_skips_event(caplog):
    event = {"title": "Board Meeting", "start_date": "", "url": "https://a.org/e/"}
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response(json.dumps({"events": [event]}))))
    assert items == []
    assert "Could not parse date: ''" in caplog.text
    assert "Skipping event https://a.org/e/" in caplog.text
```

`find_item` finds a meeting by a value, not by its position in the list. Positions shift whenever the saved file is refreshed.

## Step 10: Build the full address, or fall back to TBD

The API splits the address into parts, so join them. Holidays have `"venue": []`, which is empty and therefore falsy, so `if not venue` handles both a missing key and an empty value:

```python
    tbd_location = {"name": "TBD", "address": ""}
```

```python
    def _parse_location(self, event):
        venue = event.get("venue")
        if not venue:
            self.logger.warning(f"No venue found: {event.get('url')}")
            return self.tbd_location

        street = venue.get("address", "").strip(" ,")
        city = venue.get("city", "")
        state = venue.get("state", "")
        zip_code = venue.get("zip", "")
        return {
            "name": html.unescape(venue.get("venue", "")),
            "address": f"{street}, {city}, {state} {zip_code}".strip(),
        }
```

`.strip(" ,")` removes spaces and commas from both ends, so `2nd Floor,` becomes `2nd Floor`.

Update `test_location`, and test the fallback:

```python
        "address": "145 Edgewood Ave., 2nd Floor, Atlanta, GA 30303",
```

```python
def test_missing_venue_is_tbd(caplog):
    event = {"url": "https://a.org/e/", "venue": []}
    with caplog.at_level(logging.WARNING):
        location = spider._parse_location(event)
    assert location == {"name": "TBD", "address": ""}
    assert "No venue found" in caplog.text
```

## Step 11: Detect closed sessions

Same pattern as [step 5](#step-5-detect-closed-sessions), reading the JSON fields. `description` is HTML, and the regex can search it as it is:

```python
    closed_re = re.compile(
        r"executive session|closed session|closed to the public", re.I
    )
```

```python
    def _parse_closed_to_public(self, event):
        text = f"{event.get('title', '')} {event.get('description', '')}"
        return bool(self.closed_re.search(html.unescape(text)))
```

```python
def test_closed_session_is_closed_to_public():
    event = {"title": "Board Meeting (Closed Session)", "description": ""}
    assert spider._parse_closed_to_public(event) is True
```

Put the method between `_parse_location` and `_parse_links`. Add `import re` at the top, and use `closed_to_public=self._parse_closed_to_public(event)` in `parse`.

## Step 12: Check part B

```shell
pytest tests/test_atl_fdha_json.py
diff city_scrapers/spiders/atl_fdha_json.py city_scrapers/spiders/solutions/atl_fdha_json_v2.py
isort . && black . && flake8 .
scrapy crawl atl_fdha_json -O "$MEETINGS_VIEWER_DATA/atl_fdha_json.json"
```

In the viewer, check that the address now includes the city and zip code, `145 Edgewood Ave., 2nd Floor, Atlanta, GA 30303`, and that any meeting with a real end time shows it.

Commit:

```shell
git commit -am "Handle errors and warnings in the FDHA spiders"
```

## What's still missing

Warnings only appear in the logs, and nobody reads the logs of a spider that runs every night on a server. If FDHA redesigned its site tonight, both spiders would log `No events found` every day and nobody would notice. [Step 6](06-signals-and-sentry.md) sends a report to Sentry when that happens.

Next: [6. Report problems to Sentry](06-signals-and-sentry.md)
