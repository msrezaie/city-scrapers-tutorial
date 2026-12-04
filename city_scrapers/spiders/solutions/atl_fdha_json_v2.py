import html
import re
from datetime import datetime

from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider
from scrapy import Request


class AtlFdhaJsonV2Spider(CityScrapersSpider):
    name = "atl_fdha_json_v2"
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

    def start_requests(self):
        for url in self.start_urls:
            yield Request(url, callback=self.parse, errback=self.handle_error)

    def handle_error(self, failure):
        self.logger.warning(
            f"Request failed: {failure.request.url} ({failure.value!r})"
        )

    def parse(self, response):
        try:
            events = response.json().get("events", [])
        except ValueError:
            self.logger.warning(f"Response is not valid JSON: {response.url}")
            return

        if not events:
            self.logger.warning(f"No events found at {response.url}")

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
