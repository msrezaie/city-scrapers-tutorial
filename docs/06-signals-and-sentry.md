# 6. Report problems to Sentry

City Scrapers spiders run every night on a server. Nobody watches them, so problems have to come to the team. Errors go to [Sentry](https://sentry.io/), which groups them into issues and alerts the people who maintain the spiders.

In this step, your spiders keep track of the problems they hit during a run. When a run ends, if anything went wrong, they send **one** error to Sentry that sums up the run.

When you're done, your spiders match the v3 solutions: [`atl_fdha_css_v3.py`](../city_scrapers/spiders/solutions/atl_fdha_css_v3.py) and [`atl_fdha_json_v3.py`](../city_scrapers/spiders/solutions/atl_fdha_json_v3.py). Both spiders get the same changes, so this step shows the CSS spider and lists the JSON differences at the end.

```shell
diff city_scrapers/spiders/solutions/atl_fdha_css_v2.py city_scrapers/spiders/solutions/atl_fdha_css_v3.py
```

## Why one error per run

Sending every warning to Sentry would turn one broken page into dozens of alerts a night, and people learn to ignore alerts that noisy. So the spider:

- keeps logging warnings as it goes, as in step 5
- records the ones that mean the run is broken: a failed request, no events, skipped events, no meetings at all
- sends a single error when the spider closes, listing everything it recorded

```
atl_fdha_css: Request failed: https://thefdha.org/events/list/ (HttpError('Ignoring non-200 response')); 0 meetings parsed (finish_reason=finished)
```

## How errors reach Sentry

The spider never calls Sentry itself:

```
your spider ──sends──▶ spider_error signal ──▶ scrapy_sentry_errors extension ──▶ sentry_sdk.capture_exception
```

- **Signals** are Scrapy's events. Scrapy sends `spider_error` when a callback raises an exception. Your spider can also send it.
- The **`scrapy_sentry_errors`** extension listens for `spider_error` and forwards each error to Sentry. It's only turned on in production, in [`settings/prod.py`](../city_scrapers/settings/prod.py):

  ```python
  SENTRY_DSN = os.getenv("SENTRY_DSN")

  EXTENSIONS = {
      "scrapy_sentry_errors.extensions.Errors": 10,
      ...
  }
  ```

So the same spider code logs the error locally, sends it to Sentry in production, and lets tests catch it by listening for the signal.

## Step 1: Track problems during the run

Give each spider instance somewhere to record problems and counts:

```python
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.problems = []
        self.meetings_parsed = 0
        self.events_skipped = 0
```

`super().__init__` runs `CityScrapersSpider`'s own setup first. Always call it when you override `__init__`.

Add a method that logs a problem and records it. Put it right after `handle_error`, which will be its first user:

```python
    def add_problem(self, problem):
        self.logger.warning(problem)
        self.problems.append(problem)
```

## Step 2: Record what breaks the run

Switch the two run-level warnings from step 5 over to `add_problem`:

```python
    def handle_error(self, failure):
        self.add_problem(f"Request failed: {failure.request.url} ({failure.value!r})")
```

```python
        events = response.css("article.cat_public-notices")
        if not events:
            self.add_problem(f"No events found at {response.url}")
```

Count skipped events and parsed meetings in the loop:

```python
            if not title or not start:
                self.logger.warning(f"Skipping event {self._parse_url(event)}")
                self.events_skipped += 1
                continue
```

```python
            meeting["status"] = self._get_status(meeting)
            meeting["id"] = self._get_id(meeting)
            self.meetings_parsed += 1
            yield meeting
```

The per-event warnings, like `No location found`, stay as plain warnings. A meeting with location `TBD` is still listed, so it doesn't need anyone's attention tonight.

## Step 3: Run code when the spider closes

Scrapy sends the `spider_closed` signal when a crawl ends. To receive it, connect a method to it when the spider is created. Scrapy creates spiders through the `from_crawler` class method, so extend it:

```python
from scrapy import Request, signals
```

```python
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(spider.spider_closed, signal=signals.spider_closed)
        return spider
```

Put `from_crawler` right after `__init__`. Scrapy calls it before anything else in the class.

- `super().from_crawler(...)` creates the spider as usual, then `connect` registers `spider.spider_closed` to run when the signal is sent.
- You can't do this in `__init__`, because the spider has no `crawler` yet at that point.

## Step 4: Sum up the run

Put `spider_closed` after `add_problem`, and `report_error` from step 5 after it. All the run-level reporting then sits together, before `parse`.

```python
    def spider_closed(self, spider, reason):
        problems = list(self.problems)
        if self.events_skipped:
            problems.append(f"{self.events_skipped} event(s) skipped")
        if reason == "finished" and self.meetings_parsed == 0:
            problems.append("0 meetings parsed")
        if not problems:
            return

        self.report_error(
            AtlFdhaCssError(
                f"{self.name}: {'; '.join(problems)} (finish_reason={reason})"
            )
        )
```

- `reason` is why the crawl ended. `"finished"` means it ran to the end. Anything else, like `"shutdown"` after `Ctrl+C`, means it was stopped early, so finding no meetings is expected and not reported.
- `list(self.problems)` copies the list, so the summary doesn't change `self.problems`.
- A clean run returns early and reports nothing.

## Step 5: Send the error

Define an exception class for the spider, above the spider class:

```python
class AtlFdhaCssError(Exception):
    """The FDHA events page could not be scraped as expected."""
```

Sentry groups errors by exception type. With its own class, each spider's problems become their own Sentry issue, instead of being mixed in with every other `Exception`.

Then send it through `spider_error`:

```python
from twisted.python.failure import Failure
```

```python
    def report_error(self, error):
        self.logger.error(str(error))
        self.crawler.signals.send_catch_log(
            signal=signals.spider_error,
            failure=Failure(error),
            response=None,
            spider=self,
        )
```

- `send_catch_log` sends a signal to every connected handler and logs any handler that fails, so a broken handler can't crash the spider.
- `spider_error` handlers expect a `failure`, so the exception is wrapped in a Twisted `Failure`. There's no response to attach, so `response=None`.
- `self.logger.error` makes the problem visible in local runs too, where Sentry isn't configured.

## Step 6: Test what gets reported

These tests need the spider connected to a crawler, as in a real run, so that `spider_closed` and `spider_error` work. Add these imports to the test file:

```python
from scrapy import Request, signals
from scrapy.utils.test import get_crawler
```

and import `AtlFdhaCssError` along with the spider:

```python
from city_scrapers.spiders.atl_fdha_css import AtlFdhaCssError, AtlFdhaCssSpider
```

Add two helpers below `freezer.stop()`:

```python
def connected_spider():
    crawler = get_crawler(AtlFdhaCssSpider)
    test_spider = AtlFdhaCssSpider.from_crawler(crawler)
    crawler.spider = test_spider
    errors = []

    def on_error(failure, **kwargs):
        errors.append(failure.value)

    test_spider._test_on_error = on_error
    crawler.signals.connect(on_error, signal=signals.spider_error)
    return test_spider, errors


def close(test_spider, reason="finished"):
    test_spider.crawler.signals.send_catch_log(
        signal=signals.spider_closed, spider=test_spider, reason=reason
    )
```

- `get_crawler` builds a crawler for tests, without running a crawl.
- `connected_spider` returns a spider plus a list that collects every error sent to `spider_error`. That list stands in for Sentry.
- `test_spider._test_on_error = on_error` keeps the handler alive. Scrapy holds signal handlers through weak references, so a handler with no other reference is garbage-collected and silently stops receiving signals.
- `close` sends `spider_closed`, as Scrapy does when a crawl ends.

Now test each case. A clean run on the saved page reports nothing:

```python
def test_clean_run_reports_nothing():
    test_spider, errors = connected_spider()
    list(test_spider.parse(test_response))
    close(test_spider)
    assert errors == []
```

`list(...)` runs `parse` to the end. `parse` is a generator, so it doesn't run until something reads from it.

A failed request is reported, with this spider's exception type:

```python
def test_failed_request_is_reported():
    test_spider, errors = connected_spider()
    failure = Failure(Exception("503 Service Unavailable"))
    failure.request = Request(test_spider.start_urls[0])
    test_spider.handle_error(failure)
    close(test_spider)
    assert len(errors) == 1
    assert isinstance(errors[0], AtlFdhaCssError)
    assert f"Request failed: {test_spider.start_urls[0]}" in str(errors[0])
```

A page with no events reports both the empty page and the empty run, in one error:

```python
def test_no_events_is_reported():
    test_spider, errors = connected_spider()
    response = HtmlResponse(url=test_response.url, body=b"<html></html>")
    list(test_spider.parse(response))
    close(test_spider)
    assert len(errors) == 1
    assert "No events found" in str(errors[0])
    assert "0 meetings parsed" in str(errors[0])
```

Skipped events are counted:

```python
def test_skipped_events_are_reported():
    test_spider, errors = connected_spider()
    body = b"""
    <article class="cat_public-notices">
      <header>
        <h4><a href="https://thefdha.org/event/a/" title="Board Meeting">x</a></h4>
      </header>
    </article>
    """
    list(test_spider.parse(HtmlResponse(url=test_response.url, body=body)))
    close(test_spider)
    assert len(errors) == 1
    assert "1 event(s) skipped" in str(errors[0])
```

And a run that was stopped early reports nothing:

```python
def test_no_meetings_not_reported_when_closed_early():
    test_spider, errors = connected_spider()
    close(test_spider, reason="shutdown")
    assert errors == []
```

That's the last assertion. Run the whole file:

```shell
pytest tests/test_atl_fdha_css.py
```

## Step 7: The JSON spider

Make the same changes to `atl_fdha_json.py` and its tests, with these differences:

| | CSS | JSON |
| --- | --- | --- |
| Exception class | `AtlFdhaCssError` | `AtlFdhaJsonError`, docstring "The FDHA events API could not be scraped as expected." |
| `add_problem` calls | failed request, no events | failed request, no events, **and** `Response is not valid JSON` |
| Skipped event warning | `self._parse_url(event)` | `event.get('url')` |
| Test responses | `HtmlResponse` | `TextResponse` through `json_response(...)`, e.g. `json_response(b'{"events": []}')` |

The JSON solution's tests also check that an invalid JSON response is reported:

```python
def test_invalid_json_is_reported():
    test_spider, errors = connected_spider()
    list(test_spider.parse(json_response(b"<html>Not JSON</html>")))
    close(test_spider)
    assert len(errors) == 1
    assert "Response is not valid JSON" in str(errors[0])
    assert "0 meetings parsed" in str(errors[0])
```

`json_response` here is the helper from step 5. It also accepts bytes like `b"..."`, because `TextResponse` takes either `str` or `bytes` when an `encoding` is given. Your step 5 tests that pass strings keep working unchanged.

## Step 8: Try it locally

Break the start URL, as in step 5, and run the spider:

```shell
scrapy crawl atl_fdha_css
```

At the end of the log you'll see the summary as an `ERROR`:

```
[atl_fdha_css] WARNING: Request failed: https://thefdha.org/nope/ (HttpError('Ignoring non-200 response'))
[atl_fdha_css] ERROR: atl_fdha_css: Request failed: https://thefdha.org/nope/ (HttpError('Ignoring non-200 response')); 0 meetings parsed (finish_reason=finished)
```

Change the URL back afterwards.

## Step 9: Try it with Sentry (optional)

If you have a Sentry project of your own, set its DSN and run with the production settings:

```shell
export SENTRY_DSN="https://<key>@<org>.ingest.sentry.io/<project>"
PYTHONPATH=. SCRAPY_SETTINGS_MODULE=city_scrapers.settings.prod scrapy crawl atl_fdha_css
```

`PYTHONPATH=.` is needed because Scrapy only adds the project folder to Python's path when it finds the settings through `scrapy.cfg`. Setting `SCRAPY_SETTINGS_MODULE` yourself skips that.

The error appears in Sentry as an `AtlFdhaCssError` issue.

Without `SENTRY_DSN`, the extension refuses to start. The log shows `ERROR: SENTRY_DSN is not configured`, followed by a traceback ending in `CloseSpider`. That's on purpose: production shouldn't run spiders that can't report errors.

Don't use the team's production DSN for experiments.

## Finish up

```shell
isort . && black . && flake8 . && pytest
diff city_scrapers/spiders/atl_fdha_css.py city_scrapers/spiders/solutions/atl_fdha_css_v3.py
diff city_scrapers/spiders/atl_fdha_json.py city_scrapers/spiders/solutions/atl_fdha_json_v3.py
git commit -am "Report FDHA spider problems to Sentry"
```

## You're done

You've built two spiders for the same agency, covering:

- analyzing a source, and choosing between HTML and an API
- generating a spider and test file with `scrapy genspider`
- CSS selectors, attributes and text, and JSON parsing
- naive local `datetime`s with `dateutil` and `strptime`
- a test for every `Meeting` field, using saved pages and a frozen date
- `errback`s, warnings, and defaults for missing data
- `from_crawler`, signals, and reporting to Sentry

That's what you need to pick up a City Scrapers issue. Look for issues labeled "good first issue" in the City Scrapers repos, and read existing spiders for other platforms: Legistar, PDF schedules, iCal feeds.

Ideas for more practice with these spiders:

- Follow `next_rest_url` in the JSON spider to read every page of results.
- Add the Zoom link from each event's description to `links`.
