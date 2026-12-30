import re

import pytest
from botocore.exceptions import ClientError

from bizplan.core.dynamodb import query_items, take_page, timestamp, update_item


class PagedTable:
    """Returns two items on each page and records the queries."""

    def __init__(self, count: int):
        self.items = [{"id": number} for number in range(count)]
        self.queries = []

    def query(self, **query):
        self.queries.append(query)
        start = query.get("ExclusiveStartKey", {"id": -1})["id"] + 1
        page = {"Items": self.items[start : start + 2]}
        if start + 2 < len(self.items):
            page["LastEvaluatedKey"] = page["Items"][-1]
        return page


def test_query_reads_all_pages():
    table = PagedTable(5)
    assert [item["id"] for item in query_items(table, IndexName="by_user")] == [0, 1, 2, 3, 4]
    assert [query["IndexName"] for query in table.queries] == ["by_user"] * 3


def test_query_reads_only_the_necessary_pages():
    table = PagedTable(5)
    assert next(query_items(table)) == {"id": 0}
    assert len(table.queries) == 1


def test_page_has_a_cursor_only_if_there_are_more_items():
    assert take_page(iter("abc"), 2, str.upper) == (["a", "b"], "B")
    assert take_page(iter("ab"), 2, str.upper) == (["a", "b"], None)
    assert take_page(iter(""), 2, str.upper) == ([], None)


def test_timestamps_have_a_fixed_length():
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", timestamp())


def test_only_a_failed_condition_means_that_the_item_does_not_exist():
    class FailingTable:
        def update_item(self, Code, ReturnValues):
            raise ClientError({"Error": {"Code": Code}}, "UpdateItem")

    assert update_item(FailingTable(), Code="ConditionalCheckFailedException") is None
    with pytest.raises(ClientError):
        update_item(FailingTable(), Code="ThrottlingException")
