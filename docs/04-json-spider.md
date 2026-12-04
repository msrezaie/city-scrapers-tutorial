# 4. Build a JSON spider

In this step you build `atl_fdha_json`, a spider that reads the same FDHA meetings from the site's JSON API instead of its HTML. The steps follow the same order as [step 3](03-css-spider.md). This page explains in full what's different and points back for what's the same.

When you're done, your work matches [`solutions/atl_fdha_json_v1.py`](../city_scrapers/spiders/solutions/atl_fdha_json_v1.py) and [`tests/solutions/test_atl_fdha_json_v1.py`](../tests/solutions/test_atl_fdha_json_v1.py).

## Step 1: Generate the spider

Use the API URL, with the category filter from [step 2, part 4](02-analyze-the-source.md#4-which-events-are-meetings), as the start URL:

```shell
scrapy genspider atl_fdha_json "Fulton-DeKalb Hospital Authority" "https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices"
```

Quote the URL: without quotes, your shell treats `?` as a special character.

`genspider` saves every page with a `.html` extension, even JSON. Replace the saved file with the tutorial's copy, under a name that matches its contents:

```shell
rm tests/files/atl_fdha_json.html
cp tests/files/atl_fdha.json tests/files/atl_fdha_json.json
```

You'll point the test at the new file name in step 7.

## Step 2: Fill in the spider's details

```python
class AtlFdhaJsonSpider(CityScrapersSpider):
    name = "atl_fdha_json"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = [
        "https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices"
    ]
```

Change `timezone` to `America/New_York`, as in the CSS spider. The API confirms it: every event has `"timezone": "America/New_York"`.

`?categories=public-notices` does the filtering the CSS spider did with `article.cat_public-notices`. Here the API leaves out holidays before they reach your spider.

## Step 3: Decide which fields to parse

The API has the same fields as the HTML, so the split is the same as in [step 3](03-css-spider.md#step-3-decide-which-fields-to-parse):

- **Parse:** `title`, `start`, `location`, `links`.
- **Fixed value:** `description=""`, `classification=BOARD`, `end=None`, `all_day=False`, `closed_to_public=False`, `time_notes=""`, `source=response.url`.

The API does have `end_date`, `all_day` and `description`. You'll read the first two in [step 5](05-errors-and-warnings.md). For now, keep this version as small as the CSS one.

Make the same edits as in step 3: use fixed values, delete the unused methods and docstrings, add `closed_to_public`, and rename `item` to `event`. Add `from datetime import datetime` at the top, because you'll need it in step 6.

## Step 4: Loop over the events

**In the browser:** open `tests/files/atl_fdha_json.json` in Firefox to get a collapsible tree, or in Chrome with **Pretty-print** ticked. Expand `events`, then the first event, and you'll see every key this step and the next ones use: `title`, `start_date`, `venue` and `url`. Firefox's **Filter JSON** box helps you find a key quickly.

**In the Scrapy shell:** open the saved response:

```shell
scrapy shell ./tests/files/atl_fdha_json.json
```

```python
>>> data = response.json()
>>> data.keys()
dict_keys(['events', 'rest_url', 'total', 'total_pages'])
>>> len(data["events"])
33
>>> data["events"][0].keys()
dict_keys(['id', ..., 'url', 'rest_url', 'title', 'description', ..., 'all_day', 'start_date', ..., 'end_date', ..., 'timezone', ..., 'venue', 'organizer', 'custom_fields'])
```

- `response.json()` parses the body into Python dicts and lists. From here on it's plain Python: no selectors, just keys.
- The meetings are the list under `"events"`. `total` and `total_pages` are for pagination (see [step 2, part 6](02-analyze-the-source.md#6-how-far-back-and-forward-does-the-list-go-and-is-it-split-into-pages)).

Change the loop in `parse` to:

```python
        for event in response.json()["events"]:
```

Each `event` is a dict.

## Step 5: Parse the title

```python
>>> event = data["events"][0]
>>> event["title"]
'Real Estate/Asset Management Meeting'
>>> data["events"][4]["title"]
'CIP &#8211; Community Innovation Project'
```

Most titles are clean. `&#8211;` is an HTML entity for "–", which WordPress stores escaped. This version leaves it as it is, and [step 5](05-errors-and-warnings.md) decodes it.

```python
    def _parse_title(self, event):
        return event["title"]
```

## Step 6: Parse the start time

```python
>>> event["start_date"]
'2025-09-11 13:00:00'
```

The API always uses the same format, so you can parse it with `strptime` and an exact format string, instead of `dateutil`, which guesses:

```python
    def _parse_start(self, event):
        return datetime.strptime(event["start_date"], "%Y-%m-%d %H:%M:%S")
```

`strptime` fails loudly if the format ever changes, rather than guessing wrong. Use an exact format when the source gives you one, and `dateutil` when the format varies.

`start_date` is local time already. Don't use `utc_start_date`: City Scrapers wants local time.

## Step 7: Set up the test file

Open `tests/test_atl_fdha_json.py` and make the same changes as in [step 3](03-css-spider.md#step-7-set-up-the-test-file), plus the new file name:

```python
test_response = file_response(
    join(dirname(__file__), "files", "atl_fdha_json.json"),
    url="https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices&start_date=2025-09-01&per_page=50",  # noqa
)
spider = AtlFdhaJsonSpider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()
```

`file_response` picks the response type from the file extension. A `.json` file gives a text response, which has `.json()`.

Delete `test_tests` and the examples, then add:

```python
def test_count():
    assert len(parsed_items) == 33
```

That's two more than the CSS spider. The saved API response goes to December 2026, while the saved HTML page stops at November.

## Step 8: Test the title and start

```python
def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"


def test_start():
    assert parsed_item["start"] == datetime(2025, 9, 11, 13, 0)
```

These match the CSS spider's values, because it's the same first meeting.

## Step 9: Parse and test the location

```python
>>> event["venue"]["venue"], event["venue"]["address"]
('The Fulton-DeKalb Hospital Authority', '145 Edgewood Ave., 2nd Floor,')
```

```python
    def _parse_location(self, event):
        return {"name": event["venue"]["venue"], "address": event["venue"]["address"]}
```

The API splits the address into `address`, `city`, `state` and `zip`, so `address` alone is incomplete. [Step 5](05-errors-and-warnings.md) joins the parts.

```python
def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor,",
    }
```

## Step 10: Parse and test the links

`url` is the event's page on the site:

```python
    def _parse_links(self, event):
        return [{"title": "Event details", "href": event["url"]}]
```

```python
def test_links():
    assert parsed_item["links"] == [
        {
            "title": "Event details",
            "href": "https://thefdha.org/event/real-estate-asset-management-meeting-0925/",  # noqa
        }
    ]
```

## Step 11: Test the fixed fields

These are the same as in [step 3, step 11](03-css-spider.md#step-11-test-the-fixed-fields): `test_description`, `test_end`, `test_time_notes`, `test_classification`, and the parametrized `test_all_day` and `test_closed_to_public`.

## Step 12: Test source, status and id

```python
def test_source():
    assert parsed_item["source"] == test_response.url


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_id():
    assert (
        parsed_item["id"]
        == "atl_fdha_json/202509111300/x/real_estate_asset_management_meeting"
    )
```

`test_source` compares against `test_response.url` to avoid repeating the long URL. Either form is fine.

## Step 13: Run it against the live site

```shell
scrapy crawl atl_fdha_json -O "$MEETINGS_VIEWER_DATA/atl_fdha_json.json"
scrapy validate atl_fdha_json
```

Open <http://localhost:3000/scrapers/atl_fdha_json> next to <http://localhost:3000/scrapers/atl_fdha_css>, and review it the same way as in [step 3, step 13](03-css-spider.md#step-13-run-it-against-the-live-site). You should see the same upcoming meetings, with the same titles and start times. Only the spider name at the start of each `id` differs.

## Step 14: Clean up and compare

```shell
isort .
black .
flake8 .
diff city_scrapers/spiders/atl_fdha_json.py city_scrapers/spiders/solutions/atl_fdha_json_v1.py
```

Then commit:

```shell
git add city_scrapers/spiders/atl_fdha_json.py tests/test_atl_fdha_json.py tests/files/atl_fdha_json.json
git commit -m "Add atl_fdha_json spider"
```

## CSS or JSON?

| | CSS | JSON |
| --- | --- | --- |
| Finding the events | A selector: `article.cat_public-notices` | A key: `response.json()["events"]` |
| Filtering | A class in the selector | A query parameter in the URL |
| Dates | Combined from an attribute and text, parsed with `dateutil` | One field in a fixed format, parsed with `strptime` |
| Breaks when | the site's HTML or CSS classes change | the API changes, which is rarer |

When a site has both, prefer the API.

Next: [5. Handle errors and warnings](05-errors-and-warnings.md)
