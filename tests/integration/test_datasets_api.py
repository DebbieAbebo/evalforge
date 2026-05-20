"""
Integration tests for the /api/v1/datasets endpoints.

Uses the real FastAPI app + a test DB session (rolled back after each test).
No mocking of service layer — we test the full stack.
"""

import pytest
from httpx import AsyncClient


pytestmark = pytest.mark.asyncio


class TestUploadDataset:
    async def test_creates_dataset_returns_201(self, client: AsyncClient) -> None:
        payload = {
            "name": "QA Benchmark v1",
            "description": "Geography questions",
            "rows": [
                {"input": "Capital of France?", "expected_output": "Paris"},
                {"input": "Capital of Germany?", "expected_output": "Berlin"},
            ],
        }
        resp = await client.post("/api/v1/datasets/", json=payload)
        assert resp.status_code == 201

        data = resp.json()
        assert data["name"] == "QA Benchmark v1"
        assert data["row_count"] == 2
        assert "id" in data
        assert "created_at" in data

    async def test_returns_422_for_empty_rows(self, client: AsyncClient) -> None:
        payload = {"name": "Empty", "rows": []}
        resp = await client.post("/api/v1/datasets/", json=payload)
        assert resp.status_code == 422

    async def test_returns_422_for_missing_name(self, client: AsyncClient) -> None:
        payload = {"rows": [{"input": "q", "expected_output": "a"}]}
        resp = await client.post("/api/v1/datasets/", json=payload)
        assert resp.status_code == 422

    async def test_row_without_input_rejected(self, client: AsyncClient) -> None:
        payload = {
            "name": "Bad dataset",
            "rows": [{"expected_output": "Paris"}],
        }
        resp = await client.post("/api/v1/datasets/", json=payload)
        assert resp.status_code == 422


class TestGetDataset:
    async def test_retrieves_created_dataset(self, client: AsyncClient) -> None:
        payload = {
            "name": "Test Dataset",
            "rows": [{"input": "2+2?", "expected_output": "4"}],
        }
        create_resp = await client.post("/api/v1/datasets/", json=payload)
        dataset_id = create_resp.json()["id"]

        get_resp = await client.get(f"/api/v1/datasets/{dataset_id}")
        assert get_resp.status_code == 200

        data = get_resp.json()
        assert data["id"] == dataset_id
        assert data["row_count"] == 1
        assert len(data["rows"]) == 1
        assert data["rows"][0]["input"] == "2+2?"

    async def test_returns_404_for_unknown_id(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/datasets/00000000-0000-0000-0000-000000000000")
        assert resp.status_code == 404
        data = resp.json()
        assert data["detail"]["code"] == "DATASET_NOT_FOUND"


class TestListDatasets:
    async def test_lists_with_pagination(self, client: AsyncClient) -> None:
        # Create 3 datasets
        for i in range(3):
            await client.post(
                "/api/v1/datasets/",
                json={
                    "name": f"Dataset {i}",
                    "rows": [{"input": "q", "expected_output": "a"}],
                },
            )

        resp = await client.get("/api/v1/datasets/?page=1&page_size=2")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) <= 2
        assert "total" in data
        assert data["page"] == 1

    async def test_invalid_page_rejected(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/datasets/?page=0")
        assert resp.status_code == 422
