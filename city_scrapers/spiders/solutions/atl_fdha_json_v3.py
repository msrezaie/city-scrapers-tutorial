import html
import re
from datetime import datetime

from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider
from scrapy import Request, signals
from twisted.python.failure import Failure


class AtlFdhaJsonV3Error(Exception):
    """The FDHA events API could not be scraped as expected."""


class AtlFdhaJsonV3Spider(CityScrapersSpider):
    name = "atl_fdha_json_v3"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = [
        "https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices"
    ]
    date_format = "%Y-%m-%d %H:%M:%S"
    tbd_location = {"name": "TBD", "address": ""}
    closed_re = re.compile(
        r"executive session|closed session|closed to the public", re.I
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.problems = []
        self.meetings_parsed = 0
        self.events_skipped = 0

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(spider.spider_closed, signal=signals.spider_closed)
        return spider

    def start_requests(self):
        for url in self.start_urls:
            yield Request(url, callback=self.parse, errback=self.handle_error)

    def handle_error(self, failure):
        self.add_problem(f"Request failed: {failure.request.url} ({failure.value!r})")

    def add_problem(self, problem):
        self.logger.warning(problem)
        self.problems.append(problem)

    def spider_closed(self, spider, reason):
        problems = list(self.problems)
        if self.events_skipped:
            problems.append(f"{self.events_skipped} event(s) skipped")
        if reason == "finished" and self.meetings_parsed == 0:
            problems.append("0 meetings parsed")
        if not problems:
            return

        self.report_error(
            AtlFdhaJsonV3Error(
                f"{self.name}: {'; '.join(problems)} (finish_reason={reason})"
            )
        )

    def report_error(self, error):
        self.logger.error(str(error))
        self.crawler.signals.send_catch_log(
            signal=signals.spider_error,
            failure=Failure(error),
            response=None,
            spider=self,
        )

    def parse(self, response):
        try:
            events = response.json().get("events", [])
        except ValueError:
            self.add_problem(f"Response is not valid JSON: {response.url}")
            return

        if not events:
            self.add_problem(f"No events found at {response.url}")

        for event in events:
            title = self._parse_title(event)
            start = self._parse_datetime(event.get("start_date"))
            if not title or not start:
                self.logger.warning(f"Skipping event {event.get('url')}")
                self.events_skipped += 1
                continue

            meeting = Meeting(
                title=title,
                description="",
                classification=BOARD,
                start=start,
                end=self._parse_end(event, start),
                all_day=event.get("all_day", False),
                closed_to_public=self._parse_closed_to_public(event),
                time_notes="",
                location=self._parse_location(event),
                links=self._parse_links(event),
                source=response.url,
            )
            meeting["status"] = self._get_status(meeting)
            meeting["id"] = self._get_id(meeting)
            self.meetings_parsed += 1
            yield meeting

    def _parse_title(self, event):
        title = html.unescape(event.get("title", ""))
        return " ".join(title.split())

    def _parse_datetime(self, value):
        try:
            return datetime.strptime(value, self.date_format)
        except (TypeError, ValueError):
            self.logger.warning(f"Could not parse date: {value!r}")
            return None

    def _parse_end(self, event, start):
        end = self._parse_datetime(event.get("end_date"))
        if end and end > start:
            return end
        return None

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

    def _parse_closed_to_public(self, event):
        text = f"{event.get('title', '')} {event.get('description', '')}"
        return bool(self.closed_re.search(html.unescape(text)))

    def _parse_links(self, event):
        return [{"title": "Event details", "href": event["url"]}]
