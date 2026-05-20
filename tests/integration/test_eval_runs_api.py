"""
Integration tests for the /api/v1/runs endpoints.
"""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio

DATASET_ROWS = [
    {"input": "Capital of France?", "expected_output": "Paris"},
    {"input": "Capital of Germany?", "expected_output": "Berlin"},
    {"input": "2 + 2?", "expected_output": "4"},
]


async def _create_dataset(client: AsyncClient, name: str = "Test Dataset") -> str:
    resp = await client.post(
        "/api/v1/datasets/",
        json={"name": name, "rows": DATASET_ROWS},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


class TestSubmitRun:
    async def test_perfect_run_returns_completed(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client)
        payload = {
            "dataset_id": dataset_id,
            "model_id": "gpt-4o-mini",
            "scorer": "exact_match",
            "actual_outputs": ["Paris", "Berlin", "4"],
        }
        resp = await client.post("/api/v1/runs/", json=payload)
        assert resp.status_code == 201

        data = resp.json()
        assert data["status"] == "completed"
        assert data["metrics"]["pass_rate"] == 1.0
        assert data["metrics"]["total"] == 3
        assert data["metrics"]["passed"] == 3

    async def test_partial_run_scores_correctly(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client)
        payload = {
            "dataset_id": dataset_id,
            "model_id": "gpt-3.5-turbo",
            "scorer": "exact_match",
            "actual_outputs": ["Paris", "London", "4"],  # Berlin -> London is wrong
        }
        resp = await client.post("/api/v1/runs/", json=payload)
        assert resp.status_code == 201

        data = resp.json()
        assert data["status"] == "completed"
        assert data["metrics"]["passed"] == 2
        assert data["metrics"]["failed"] == 1
        assert round(data["metrics"]["pass_rate"], 4) == round(2 / 3, 4)

    async def test_wrong_output_count_returns_422(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client)
        payload = {
            "dataset_id": dataset_id,
            "model_id": "test-model",
            "scorer": "exact_match",
            "actual_outputs": ["Paris"],  # Only 1 output for 3-row dataset
        }
        resp = await client.post("/api/v1/runs/", json=payload)
        assert resp.status_code == 422

    async def test_nonexistent_dataset_returns_404(self, client: AsyncClient) -> None:
        payload = {
            "dataset_id": "00000000-0000-0000-0000-000000000000",
            "model_id": "test-model",
            "scorer": "exact_match",
            "actual_outputs": ["a"],
        }
        resp = await client.post("/api/v1/runs/", json=payload)
        assert resp.status_code == 404


class TestGetRun:
    async def test_retrieves_run_with_results(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client)
        create_resp = await client.post(
            "/api/v1/runs/",
            json={
                "dataset_id": dataset_id,
                "model_id": "claude-3-haiku",
                "scorer": "exact_match",
                "actual_outputs": ["Paris", "Berlin", "4"],
            },
        )
        run_id = create_resp.json()["id"]

        get_resp = await client.get(f"/api/v1/runs/{run_id}")
        assert get_resp.status_code == 200

        data = get_resp.json()
        assert data["id"] == run_id
        assert data["results"] is not None
        assert len(data["results"]) == 3
        assert all("passed" in r for r in data["results"])

    async def test_returns_404_for_unknown_run(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/runs/00000000-0000-0000-0000-000000000000")
        assert resp.status_code == 404


class TestListRuns:
    async def test_list_all_runs(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client, "List Runs Dataset")
        for model in ["gpt-4o", "gpt-3.5-turbo"]:
            await client.post(
                "/api/v1/runs/",
                json={
                    "dataset_id": dataset_id,
                    "model_id": model,
                    "scorer": "exact_match",
                    "actual_outputs": ["Paris", "Berlin", "4"],
                },
            )

        resp = await client.get("/api/v1/runs/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 2

    async def test_filter_by_dataset_id(self, client: AsyncClient) -> None:
        dataset_id = await _create_dataset(client, "Filtered Dataset")
        await client.post(
            "/api/v1/runs/",
            json={
                "dataset_id": dataset_id,
                "model_id": "test-model",
                "scorer": "exact_match",
                "actual_outputs": ["Paris", "Berlin", "4"],
            },
        )

        resp = await client.get(f"/api/v1/runs/?dataset_id={dataset_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert all(r["dataset_id"] == dataset_id for r in data["items"])
