import json
import logging
from datetime import datetime
from os.path import dirname, join

import pytest
from city_scrapers_core.constants import BOARD, PASSED, TENTATIVE
from city_scrapers_core.utils import file_response
from freezegun import freeze_time
from scrapy import Request
from scrapy.http import TextResponse
from twisted.python.failure import Failure

from city_scrapers.spiders.solutions.atl_fdha_json_v2 import AtlFdhaJsonV2Spider

test_response = file_response(
    join(dirname(dirname(__file__)), "files", "atl_fdha.json"),
    url="https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices&start_date=2025-09-01&per_page=50",  # noqa
)
spider = AtlFdhaJsonV2Spider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()


def json_response(body):
    return TextResponse(
        url=test_response.url, body=body.encode("utf-8"), encoding="utf-8"
    )


def find_item(start):
    return next(item for item in parsed_items if item["start"] == start)


def test_count():
    assert len(parsed_items) == 33


def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"
    assert (
        find_item(datetime(2025, 11, 18, 12, 0))["title"]
        == "CIP – Community Innovation Project"
    )


def test_description():
    assert parsed_item["description"] == ""


def test_start():
    assert parsed_item["start"] == datetime(2025, 9, 11, 13, 0)


def test_end():
    assert parsed_item["end"] is None
    assert find_item(datetime(2026, 8, 17, 9, 0))["end"] == datetime(2026, 8, 17, 10)


def test_time_notes():
    assert parsed_item["time_notes"] == ""


def test_id():
    assert (
        parsed_item["id"]
        == "atl_fdha_json_v2/202509111300/x/real_estate_asset_management_meeting"
    )


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor, Atlanta, GA 30303",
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


def test_invalid_json_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response("<html>Not JSON</html>")))
    assert items == []
    assert "Response is not valid JSON" in caplog.text


def test_no_events_logs_warning(caplog):
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response('{"events": []}')))
    assert items == []
    assert "No events found" in caplog.text


def test_missing_start_skips_event(caplog):
    event = {"title": "Board Meeting", "start_date": "", "url": "https://a.org/e/"}
    with caplog.at_level(logging.WARNING):
        items = list(spider.parse(json_response(json.dumps({"events": [event]}))))
    assert items == []
    assert "Could not parse date: ''" in caplog.text
    assert "Skipping event https://a.org/e/" in caplog.text


def test_missing_venue_is_tbd(caplog):
    event = {"url": "https://a.org/e/", "venue": []}
    with caplog.at_level(logging.WARNING):
        location = spider._parse_location(event)
    assert location == {"name": "TBD", "address": ""}
    assert "No venue found" in caplog.text


def test_closed_session_is_closed_to_public():
    event = {"title": "Board Meeting (Closed Session)", "description": ""}
    assert spider._parse_closed_to_public(event) is True
