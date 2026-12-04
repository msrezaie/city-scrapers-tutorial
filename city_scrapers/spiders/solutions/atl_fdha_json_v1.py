from datetime import datetime

from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider


class AtlFdhaJsonV1Spider(CityScrapersSpider):
    name = "atl_fdha_json_v1"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = [
        "https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices"
    ]

    def parse(self, response):
        for event in response.json()["events"]:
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

    def _parse_title(self, event):
        return event["title"]

    def _parse_start(self, event):
        return datetime.strptime(event["start_date"], "%Y-%m-%d %H:%M:%S")

    def _parse_location(self, event):
        return {"name": event["venue"]["venue"], "address": event["venue"]["address"]}

    def _parse_links(self, event):
        return [{"title": "Event details", "href": event["url"]}]
