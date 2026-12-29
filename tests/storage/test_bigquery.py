"""The real BigQuery client with a stubbed connection, so its own encoding of the row is part of the test."""

import json

from google.auth.credentials import AnonymousCredentials
from google.cloud import bigquery

from winterload.storage import bigquery as bigquery_storage


class FakeResponse:
    status_code = 200
    headers = {"content-type": "application/json"}
    content = b"{}"

    def json(self):
        return {}


class FakeConnection:
    is_mtls = False

    def __init__(self):
        self.bodies = []

    def request(self, **kwargs):
        self.bodies.append(json.loads(kwargs["data"]))
        return FakeResponse()


def test_a_marker_reaches_bigquery_as_plain_json(monkeypatch):
    # The final test writes its marker only once, so a row the client cannot encode would fail there first.
    monkeypatch.setattr(bigquery_storage.settings, "gcp_project_id", "project")
    connection = FakeConnection()
    storage = bigquery_storage.BigQueryStorage()
    storage.client = bigquery.Client(project="project", credentials=AnonymousCredentials(), _http=connection)

    storage.write_marker("final_test_year_access", {"access_count": 1})

    [row] = connection.bodies[0]["rows"]
    assert row["json"]["key"] == "final_test_year_access"
    assert json.loads(row["json"]["data"]) == {"access_count": 1}
    assert row["json"]["updated_at"].endswith("+00:00")
