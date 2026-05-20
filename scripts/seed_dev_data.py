#!/usr/bin/env python3
"""
Seed script for local development.

Inserts a handful of realistic-looking datasets and eval runs
so the dev environment isn't empty after first setup.

Usage:
    python scripts/seed_dev_data.py
    # or via Makefile:
    make seed-db
"""

import asyncio
import sys
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.logging import configure_logging
from app.db.session import get_session_factory
from app.schemas.dataset import DatasetCreate, DatasetRow
from app.schemas.eval_run import EvalRunCreate
from app.services.dataset_service import create_dataset
from app.services.eval_run_service import create_and_execute_run

configure_logging()

GEOGRAPHY_DATASET = DatasetCreate(
    name="geography-capitals-v1",
    description="Basic world geography: country → capital city mapping",
    rows=[
        DatasetRow(input="What is the capital of France?", expected_output="Paris"),
        DatasetRow(input="What is the capital of Germany?", expected_output="Berlin"),
        DatasetRow(input="What is the capital of Japan?", expected_output="Tokyo"),
        DatasetRow(input="What is the capital of Brazil?", expected_output="Brasília"),
        DatasetRow(input="What is the capital of Australia?", expected_output="Canberra"),
        DatasetRow(input="What is the capital of Canada?", expected_output="Ottawa"),
        DatasetRow(input="What is the capital of Argentina?", expected_output="Buenos Aires"),
        DatasetRow(input="What is the capital of Nigeria?", expected_output="Abuja"),
    ],
)

MATH_DATASET = DatasetCreate(
    name="arithmetic-basics-v1",
    description="Simple arithmetic evaluation — tests numeric output formatting",
    rows=[
        DatasetRow(input="What is 12 + 8?", expected_output="20"),
        DatasetRow(input="What is 100 - 37?", expected_output="63"),
        DatasetRow(input="What is 6 × 7?", expected_output="42"),
        DatasetRow(input="What is 144 ÷ 12?", expected_output="12"),
        DatasetRow(input="What is 2 to the power of 8?", expected_output="256"),
    ],
)

# Simulated model outputs — gpt-4o-mini gets geography mostly right
GPT4O_MINI_GEO_OUTPUTS = [
    "Paris",
    "Berlin",
    "Tokyo",
    "Brasília",
    "Canberra",
    "Ottawa",
    "Buenos Aires",
    "Lagos",   # Wrong — common mistake, Abuja is capital not Lagos
]

# Simulated math outputs — perfect score
GPT4O_MINI_MATH_OUTPUTS = ["20", "63", "42", "12", "256"]


async def main() -> None:
    factory = get_session_factory()
    async with factory() as session:
        print("Seeding geography dataset...")
        geo_dataset = await create_dataset(session, GEOGRAPHY_DATASET)
        print(f"  Created: {geo_dataset.id} ({geo_dataset.row_count} rows)")

        print("Seeding math dataset...")
        math_dataset = await create_dataset(session, MATH_DATASET)
        print(f"  Created: {math_dataset.id} ({math_dataset.row_count} rows)")

        print("Running gpt-4o-mini eval on geography...")
        geo_run = await create_and_execute_run(
            db=session,
            payload=EvalRunCreate(
                dataset_id=geo_dataset.id,
                model_id="gpt-4o-mini",
                scorer="exact_match",
            ),
            actual_outputs=GPT4O_MINI_GEO_OUTPUTS,
        )
        print(f"  Run {geo_run.id}: pass_rate={geo_run.metrics['pass_rate']}")  # type: ignore[index]

        print("Running gpt-4o-mini eval on math...")
        math_run = await create_and_execute_run(
            db=session,
            payload=EvalRunCreate(
                dataset_id=math_dataset.id,
                model_id="gpt-4o-mini",
                scorer="exact_match",
            ),
            actual_outputs=GPT4O_MINI_MATH_OUTPUTS,
        )
        print(f"  Run {math_run.id}: pass_rate={math_run.metrics['pass_rate']}")  # type: ignore[index]

        await session.commit()
        print("\nSeed complete.")
        print(f"  Datasets: 2")
        print(f"  Eval runs: 2")
        print(f"\nAPI: http://localhost:8000/docs")


if __name__ == "__main__":
    asyncio.run(main())
