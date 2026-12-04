from city_scrapers_core.constants import BOARD
from city_scrapers_core.items import Meeting
from city_scrapers_core.spiders import CityScrapersSpider
from dateutil.parser import parse


class AtlFdhaCssV1Spider(CityScrapersSpider):
    name = "atl_fdha_css_v1"
    agency = "Fulton-DeKalb Hospital Authority"
    timezone = "America/New_York"
    start_urls = ["https://thefdha.org/events/list/"]

    def parse(self, response):
        for event in response.css("article.cat_public-notices"):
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
        return event.css("h4 a::attr(title)").get()

    def _parse_start(self, event):
        date = event.css("header time::attr(datetime)").get()
        time = event.css(".tribe-event-date-start::text").get().split("@")[-1]
        return parse(f"{date} {time}")

    def _parse_location(self, event):
        name = event.css(".tribe-events-calendar-list__event-venue-title::text")
        address = event.css(".tribe-events-calendar-list__event-venue-address::text")
        return {"name": name.get().strip(), "address": address.get().strip()}

    def _parse_links(self, event):
        return [{"title": "Event details", "href": event.css("h4 a::attr(href)").get()}]
