import re

from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider
from dateutil.parser import ParserError, parse
from scrapy import Request, signals
from twisted.python.failure import Failure


class AtlFdhaCssV3Error(Exception):
    """The FDHA events page could not be scraped as expected."""


class AtlFdhaCssV3Spider(CityScrapersSpider):
    name = "atl_fdha_css_v3"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = ["https://thefdha.org/events/list/"]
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
            AtlFdhaCssV3Error(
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
        events = response.css("article.cat_public-notices")
        if not events:
            self.add_problem(f"No events found at {response.url}")

        for event in events:
            title = self._parse_title(event)
            start = self._parse_start(event)
            if not title or not start:
                self.logger.warning(f"Skipping event {self._parse_url(event)}")
                self.events_skipped += 1
                continue

            meeting = Meeting(
                title=title,
                description="",
                classification=BOARD,
                start=start,
                end=None,
                all_day=False,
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
        title = event.css("h4 a::attr(title)").get(default="")
        return " ".join(title.split())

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

    def _parse_closed_to_public(self, event):
        title = self._parse_title(event)
        description = " ".join(
            event.css(".tribe-events-calendar-list__event-description ::text").getall()
        )
        return bool(self.closed_re.search(f"{title} {description}"))

    def _parse_links(self, event):
        return [{"title": "Event details", "href": self._parse_url(event)}]

    def _parse_url(self, event):
        return event.css("h4 a::attr(href)").get()
