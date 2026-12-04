# 2. Analyze the source

Spend time with the website before writing any code. Most spider bugs come from not understanding the page well enough: a selector that matches the wrong element, a date with no year, events that aren't meetings, a second page you didn't know about.

This page walks through the questions to ask about any agency's site, answered for the one in this tutorial: the **Fulton-DeKalb Hospital Authority (FDHA)** in Atlanta. Open the site in your browser and follow along.

## The checklist

1. Where are the meetings listed?
2. Is there an API behind the page?
3. Does `robots.txt` allow scraping?
4. Which events are meetings?
5. What does each field look like?
6. How far back and forward does the list go, and is it split into pages?
7. What do you need to save for the tests?

## 1. Where are the meetings listed?

Find the page a resident would use to look up the next meeting. Common places:

- a "Meetings", "Calendar", "Events" or "Public notices" page
- a meetings portal such as Legistar, Granicus, BoardDocs or CivicClerk
- a PDF of the year's schedule

**FDHA:** The events list is at <https://thefdha.org/events/list/>. Each event shows a title, date, time and venue, and links to its own page.

## 2. Is there an API behind the page?

Many sites load their data from a JSON API, and an API is usually easier and more stable to scrape than HTML. To look for one:

- Open your browser's developer tools, go to the **Network** tab, filter by **Fetch/XHR**, and reload the page. Watch for responses that are JSON.
- View the page source (`Ctrl+U` / `Cmd+Option+U`) and search for `api`, `json` or `wp-json`.
- Look at the footer for "powered by" hints, or at the HTML class names. Names like `tribe-events-...` point to a known plugin.

**FDHA:** The page source has this tag:

```html
<link rel="alternate" href="https://thefdha.org/wp-json/tribe/events/v1/" />
```

`/wp-json/` is the WordPress REST API, and `tribe/events/v1` is The Events Calendar's part of it. Open <https://thefdha.org/wp-json/tribe/events/v1/events> in your browser. It returns the same events as JSON.

So FDHA offers two ways in: the HTML page and the JSON API. That's why this tutorial uses it. You'll scrape the same meetings with CSS selectors in step 3 and from JSON in step 4.

When both are available, prefer the API. Its field names don't change when the site is redesigned. Use CSS when there's no API, which is common.

## 3. Does `robots.txt` allow scraping?

Open `https://<site>/robots.txt`. It lists paths that crawlers are asked not to visit. Scrapy follows it automatically (`ROBOTSTXT_OBEY = True` in [`settings/base.py`](../city_scrapers/settings/base.py)). If the pages you need are disallowed, raise it with your team before going further.

**FDHA:** <https://thefdha.org/robots.txt> has `Disallow:` with nothing after it, which means everything is allowed.

## 4. Which events are meetings?

Agency calendars often mix meetings with holidays, office closures, trainings and community events. Find a reliable way to tell them apart. Look for:

- a category, tag or type on each event
- a separate page or filter just for meetings
- words in the title, as a last resort

**FDHA:** The list has holidays such as `Holiday | Labor Day` mixed in with meetings. In the HTML, every event's `<article>` has a class for its category:

```html
<article class="tribe-events-calendar-list__event ... cat_public-notices">
<article class="tribe-events-calendar-list__event ... cat_all-events">
```

Meetings are `cat_public-notices`, and holidays are only `cat_all-events`. The API takes the same category as a query parameter: `?categories=public-notices` returns only meetings.

## 5. What does each field look like?

Go through the `Meeting` fields from [step 1](01-city-scrapers-basics.md#the-meeting-item) and find each one on the page. Note anything unusual, because that's where the parsing logic goes.

**FDHA, in the HTML:**

| Field | Where it is | Watch out for |
| --- | --- | --- |
| title | `title` attribute of the link in the `<h4>` | Clean already, unlike the link text, which has extra whitespace |
| start date | `datetime="2025-09-18"` attribute on the `<time>` | Always has a year, unlike the visible text |
| start time | visible text `September 18, 2025 @ 2:00 pm` | Events in the current year drop the year: `March 5 @ 1:00 pm`. Holidays have no `@` and no time |
| end | not shown | |
| location | venue name and address in the `<address>` | Address has a double comma: `2nd Floor,, Atlanta, GA, United States` |
| links | the title link goes to the event page | No agenda or minutes links in the list |
| classification | all are board or board-committee meetings | Use `BOARD` |
| closed to public | nothing says so | |
| cancelled | no cancelled meetings at the moment | `_get_status` checks the title in case one appears |

**FDHA, in the JSON:**

| Field | Key | Watch out for |
| --- | --- | --- |
| title | `title` | HTML entities: `CIP &#8211; Community Innovation Project` |
| start, end | `start_date`, `end_date` | `"2025-09-18 14:00:00"`, local time. `end_date` usually equals `start_date`, which means "unknown" |
| all day | `all_day` | `true` for holidays only |
| location | `venue.venue`, `venue.address`, `venue.city`, `venue.state`, `venue.zip` | `venue.address` alone is incomplete: `145 Edgewood Ave., 2nd Floor,` |
| links | `url` | The event page |
| description | `description` | HTML containing Zoom links |

**Timezone:** FDHA is in Atlanta, so the timezone is `America/New_York`. The API confirms it with `"timezone": "America/New_York"`.

## 6. How far back and forward does the list go, and is it split into pages?

**FDHA:**

- `/events/list/` shows upcoming events only. Adding `?tribe-bar-date=2025-09-01` lists events from that date on.
- The API also returns upcoming events by default. It returns 10 per page (`per_page`), and the response includes `total`, `total_pages` and a `next_rest_url` for the next page. `start_date` and `per_page` change the range and the page size.

For this tutorial, the spiders request only the first page of upcoming meetings, which covers FDHA's schedule. Following `next_rest_url` would be a good exercise once you finish.

## 7. What do you need to save for the tests?

Tests run against saved copies of the pages, so save each URL your spider requests. Pick a range that covers the interesting cases (past and upcoming meetings, holidays, odd titles), not just the next two meetings.

`scrapy fetch` downloads a page the same way your spider will, with the same User-Agent and `robots.txt` handling:

```shell
scrapy fetch --nolog "https://thefdha.org/events/list/?tribe-bar-date=2025-09-01" > tests/files/atl_fdha.html
scrapy fetch --nolog "https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices&start_date=2025-09-01&per_page=50" > tests/files/atl_fdha.json
```

**This tutorial's copies are already saved** as [`tests/files/atl_fdha.html`](../tests/files/atl_fdha.html) and [`tests/files/atl_fdha.json`](../tests/files/atl_fdha.json). Use them, not fresh downloads, so the meetings you parse match the expected values in this guide.

## Two ways to explore a page

You'll spend a lot of the next steps finding the element or key that holds each field. There are two tools for this, and you can use either one, or both:

- **Your browser's developer tools** show the page and its HTML side by side. Point at a meeting and you see exactly which element holds its title, date or venue. This is usually the easiest way to start.
- **`scrapy shell`** runs your selectors through Scrapy itself, on the same HTML your spider receives. Use it to confirm a selector before you put it in the spider.

The guides show both at each step.

### In the browser

Open <https://thefdha.org/events/list/> in Chrome, Firefox or Edge.

1. **Open the developer tools.** Right-click a meeting's title and choose **Inspect**. The **Elements** panel (**Inspector** in Firefox) opens with that element selected. You can also press `F12`, `Ctrl+Shift+I` on Windows and Linux, or `Cmd+Option+I` on macOS.
2. **Pick elements on the page.** Click the arrow icon in the top-left corner of the panel, or press `Ctrl+Shift+C` (`Cmd+Shift+C` on macOS), then hover over the page. Each element is highlighted with its tag and classes. Click to jump to it in the HTML.
3. **Read what you need from the HTML.** For each field, note the tag, its classes, and any attribute that holds the value, e.g. `<time datetime="2025-09-11">` or `<a title="..." href="...">`. Walk up the tree to find the element that wraps one whole meeting. On FDHA, that's an `<article>` with the class `cat_public-notices`.
4. **Test a selector.** Press `Ctrl+F` (`Cmd+F` on macOS) in the Elements panel and type a CSS selector, such as `article.cat_public-notices`. The browser highlights the matches and shows a count. You can also use the **Console** tab:

   ```javascript
   document.querySelectorAll("article.cat_public-notices").length
   document.querySelector("article.cat_public-notices h4 a").getAttribute("title")
   ```

Keep these differences in mind:

- **The browser shows the page after JavaScript has run. Scrapy sees the HTML as the server sent it.** If an element shows up in the developer tools but not in **View Page Source** (`Ctrl+U`, or `Cmd+Option+U` on macOS) or in `scrapy shell`, JavaScript added it. Look for the API it came from in the **Network** tab. On FDHA, the events are in the HTML the server sends, so both tools see the same elements.
- **Avoid "Copy selector".** The developer tools can copy a selector for an element, but it's usually a long chain of positions like `div:nth-child(3) > article`, which breaks as soon as the page changes. Write your own from meaningful classes and tags.
- **`::text` and `::attr(...)` only work in Scrapy.** In the browser, use `.textContent` and `.getAttribute("...")` instead.
- **The live page shows today's meetings, not the saved ones.** To see the exact page the guide's counts come from, open `tests/files/atl_fdha.html` in your browser (**File > Open File**, or drag it into a tab) and inspect that. It may look a little different from the live page, but the HTML is the same.

For the JSON API, open <https://thefdha.org/wp-json/tribe/events/v1/events> (or the saved `tests/files/atl_fdha.json`) in the browser. Firefox shows JSON as a collapsible tree with a filter box. In Chrome, tick **Pretty-print**. You can also select the request in the developer tools' **Network** tab and open its **Preview** tab.

### In `scrapy shell`

`scrapy shell` opens an interactive Python session with a page loaded as `response`. It works with a saved file as well as a URL, so you can explore offline:

```shell
scrapy shell ./tests/files/atl_fdha.html
```

```python
>>> len(response.css("article"))
36
>>> len(response.css("article.cat_public-notices"))
31
>>> response.css("article.cat_public-notices")[0].css("h4 a::attr(title)").get()
'Real Estate/Asset Management Meeting'
```

The `./` matters: without it, Scrapy treats the path as a URL. Exit with `exit()`.

A good routine: **find** the element in the browser, then **confirm** the selector in `scrapy shell` before you put it in your spider.

Next: [3. Build a CSS spider](03-css-spider.md)
