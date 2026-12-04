import re

from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider
from dateutil.parser import ParserError, parse
from scrapy import Request


class AtlFdhaCssV2Spider(CityScrapersSpider):
    name = "atl_fdha_css_v2"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = ["https://thefdha.org/events/list/"]
    tbd_location = {"name": "TBD", "address": ""}
    closed_re = re.compile(
        r"executive session|closed session|closed to the public", re.I
    )

    def start_requests(self):
        for url in self.start_urls:
            yield Request(url, callback=self.parse, errback=self.handle_error)

    def handle_error(self, failure):
        self.logger.warning(
            f"Request failed: {failure.request.url} ({failure.value!r})"
        )

    def parse(self, response):
        events = response.css("article.cat_public-notices")
        if not events:
            self.logger.warning(f"No events found at {response.url}")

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
