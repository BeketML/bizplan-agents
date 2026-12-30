import pytest
from botocore.exceptions import ClientError

from business_plan_assistant.platform.dynamodb import query_items, update_existing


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


def ids(items) -> list[int]:
    return [item["id"] for item in items]


def test_query_reads_all_pages():
    table = PagedTable(5)
    assert ids(query_items(table, IndexName="by-date")) == [0, 1, 2, 3, 4]
    assert [query["IndexName"] for query in table.queries] == ["by-date"] * 3


def test_query_stops_at_the_limit():
    table = PagedTable(5)
    assert ids(query_items(table, 2)) == [0, 1]
    assert [query["Limit"] for query in table.queries] == [2]
    assert ids(query_items(table, 3)) == [0, 1, 2]


def test_query_reads_only_the_necessary_pages():
    table = PagedTable(5)
    assert next(query_items(table)) == {"id": 0}
    assert len(table.queries) == 1


def test_only_a_failed_condition_means_that_the_item_does_not_exist():
    class FailingTable:
        def update_item(self, Code):
            raise ClientError({"Error": {"Code": Code}}, "UpdateItem")

    assert update_existing(FailingTable(), Code="ConditionalCheckFailedException") is False
    with pytest.raises(ClientError):
        update_existing(FailingTable(), Code="ThrottlingException")
