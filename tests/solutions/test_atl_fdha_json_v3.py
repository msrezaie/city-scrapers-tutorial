from datetime import datetime
from os.path import dirname, join

import pytest
from city_scrapers_core.constants import PASSED, TENTATIVE
from city_scrapers_core.utils import file_response
from freezegun import freeze_time
from scrapy import Request, signals
from scrapy.http import TextResponse
from scrapy.utils.test import get_crawler
from twisted.python.failure import Failure

from city_scrapers.spiders.solutions.atl_fdha_json_v3 import (
    AtlFdhaJsonV3Error,
    AtlFdhaJsonV3Spider,
)

test_response = file_response(
    join(dirname(dirname(__file__)), "files", "atl_fdha.json"),
    url="https://thefdha.org/wp-json/tribe/events/v1/events?categories=public-notices&start_date=2025-09-01&per_page=50",  # noqa
)
spider = AtlFdhaJsonV3Spider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()


def connected_spider():
    crawler = get_crawler(AtlFdhaJsonV3Spider)
    test_spider = AtlFdhaJsonV3Spider.from_crawler(crawler)
    crawler.spider = test_spider
    errors = []

    def on_error(failure, **kwargs):
        errors.append(failure.value)

    test_spider._test_on_error = on_error
    crawler.signals.connect(on_error, signal=signals.spider_error)
    return test_spider, errors


def close(test_spider, reason="finished"):
    test_spider.crawler.signals.send_catch_log(
        signal=signals.spider_closed, spider=test_spider, reason=reason
    )


def test_count():
    assert len(parsed_items) == 33


def test_title():
    assert parsed_item["title"] == "Real Estate/Asset Management Meeting"


def test_start():
    assert parsed_item["start"] == datetime(2025, 9, 11, 13, 0)


def test_id():
    assert (
        parsed_item["id"]
        == "atl_fdha_json_v3/202509111300/x/real_estate_asset_management_meeting"
    )


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor, Atlanta, GA 30303",
    }


@pytest.mark.parametrize("item", parsed_items)
def test_closed_to_public(item):
    assert item["closed_to_public"] is False


def test_clean_run_reports_nothing():
    test_spider, errors = connected_spider()
    list(test_spider.parse(test_response))
    close(test_spider)
    assert errors == []


def test_failed_request_is_reported():
    test_spider, errors = connected_spider()
    failure = Failure(Exception("503 Service Unavailable"))
    failure.request = Request(test_spider.start_urls[0])
    test_spider.handle_error(failure)
    close(test_spider)
    assert len(errors) == 1
    assert isinstance(errors[0], AtlFdhaJsonV3Error)
    assert f"Request failed: {test_spider.start_urls[0]}" in str(errors[0])


def json_response(body):
    return TextResponse(url=test_response.url, body=body, encoding="utf-8")


def test_invalid_json_is_reported():
    test_spider, errors = connected_spider()
    list(test_spider.parse(json_response(b"<html>Not JSON</html>")))
    close(test_spider)
    assert len(errors) == 1
    assert "Response is not valid JSON" in str(errors[0])
    assert "0 meetings parsed" in str(errors[0])


def test_no_events_is_reported():
    test_spider, errors = connected_spider()
    list(test_spider.parse(json_response(b'{"events": []}')))
    close(test_spider)
    assert len(errors) == 1
    assert "No events found" in str(errors[0])
    assert "0 meetings parsed" in str(errors[0])


def test_skipped_events_are_reported():
    test_spider, errors = connected_spider()
    body = b'{"events": [{"title": "Board Meeting", "url": "https://a.org/e/"}]}'
    list(test_spider.parse(json_response(body)))
    close(test_spider)
    assert len(errors) == 1
    assert "1 event(s) skipped" in str(errors[0])


def test_no_meetings_not_reported_when_closed_early():
    test_spider, errors = connected_spider()
    close(test_spider, reason="shutdown")
    assert errors == []
