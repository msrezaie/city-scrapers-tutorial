import logging
from datetime import datetime
from os.path import dirname, join

import pytest
from city_scrapers_core.constants import BOARD, PASSED, TENTATIVE
from city_scrapers_core.utils import file_response
from freezegun import freeze_time
from scrapy import Request
from scrapy.http import HtmlResponse
from twisted.python.failure import Failure

from city_scrapers.spiders.solutions.atl_fdha_css_v2 import AtlFdhaCssV2Spider

test_response = file_response(
    join(dirname(dirname(__file__)), "files", "atl_fdha.html"),
    url="https://thefdha.org/events/list/?tribe-bar-date=2025-09-01",
)
spider = AtlFdhaCssV2Spider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()


def html_response(body):
    return HtmlResponse(
        url=test_response.url, body=body.encode("utf-8"), encoding="utf-8"
    )


def test_count():
    assert len(parsed_items) == 31


def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"


def test_description():
    assert parsed_item["description"] == ""


def test_start():
    assert parsed_item["start"] == datetime(2025, 9, 11, 13, 0)


def test_end():
    assert parsed_item["end"] is None


def test_time_notes():
    assert parsed_item["time_notes"] == ""


def test_id():
    assert (
        parsed_item["id"]
        == "atl_fdha_css_v2/202509111300/x/real_estate_asset_management_meeting"
    )


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor, Atlanta, GA",
    }


def test_source():
    assert parsed_item["source"] == test_response.url


def test_links():
    assert parsed_item["links"] == [
        {
            "title": "Event details",
            "href": "https://thefdha.org/event/real-estate-asset-management-meeting-0925/",  # noqa
        }
    ]


def test_classification():
    assert parsed_item["classification"] == BOARD


@pytest.mark.parametrize("item", parsed_items)
def test_all_day(item):
    assert item["all_day"] is False


@pytest.mark.parametrize("item", parsed_items)
def test_closed_to_public(item):
    assert item["closed_to_public"] is False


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


def test_no_events_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(html_response("<html></html>")))
    assert items == []
    assert "No events found" in caplog.text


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
