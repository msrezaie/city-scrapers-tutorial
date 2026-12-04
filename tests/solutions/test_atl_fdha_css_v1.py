from datetime import datetime
from os.path import dirname, join

import pytest
from city_scrapers_core.constants import BOARD, PASSED, TENTATIVE
from city_scrapers_core.utils import file_response
from freezegun import freeze_time

from city_scrapers.spiders.solutions.atl_fdha_css_v1 import AtlFdhaCssV1Spider

test_response = file_response(
    join(dirname(dirname(__file__)), "files", "atl_fdha.html"),
    url="https://thefdha.org/events/list/?tribe-bar-date=2025-09-01",
)
spider = AtlFdhaCssV1Spider()

freezer = freeze_time("2026-11-01")
freezer.start()

parsed_items = [item for item in spider.parse(test_response)]
parsed_item = parsed_items[0]

freezer.stop()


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
        == "atl_fdha_css_v1/202509111300/x/real_estate_asset_management_meeting"
    )


def test_status():
    assert parsed_item["status"] == PASSED
    assert parsed_items[-1]["status"] == TENTATIVE


def test_location():
    assert parsed_item["location"] == {
        "name": "The Fulton-DeKalb Hospital Authority",
        "address": "145 Edgewood Ave., 2nd Floor,, Atlanta, GA, United States",
    }


def test_source():
    assert (
        parsed_item["source"]
        == "https://thefdha.org/events/list/?tribe-bar-date=2025-09-01"
    )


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
