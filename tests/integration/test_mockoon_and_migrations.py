"""Integration tests executing Mockoon CLI and PostgreSQL 16 + Alembic migrations."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel

from tradeshock_agent_runtime.providers import (
    OpenAICompatibleEmbeddingProvider,
    OpenAICompatibleLLMProvider,
    ProviderConfig,
)
from tradeshock_domain.errors import ExternalProviderError

REPO_ROOT = Path(__file__).resolve().parents[2]
MOCKOON_DATA = REPO_ROOT / "tests" / "fixtures" / "mockoon" / "openai-compatible-mock.json"


class MockEventAnalysis(BaseModel):
    summary: str
    severity: str


def _wait_for_port(url: str, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(url, timeout=1.0)
            if resp.status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Mockoon did not become ready at {url}")


@pytest.mark.integration
async def test_mockoon_openai_compatible_llm_and_embeddings() -> None:
    if shutil.which("mockoon-cli") is None:
        pytest.skip("mockoon-cli not installed")

    port = 4019
    proc = subprocess.Popen(
        [
            "mockoon-cli",
            "start",
            "--data",
            str(MOCKOON_DATA),
            "--hostname",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        base_url = f"http://127.0.0.1:{port}"
        _wait_for_port(f"{base_url}/v1/chat/completions")

        llm = OpenAICompatibleLLMProvider(
            ProviderConfig(
                base_url=base_url,
                model="mock-model-v1",
                provider_name="mockoon",
                max_retries=1,
            )
        )
        result = await llm.complete_structured(
            system_prompt="Return JSON summary and severity.",
            user_prompt="Port closure at supplier site.",
            response_model=MockEventAnalysis,
            correlation_id="cid-mockoon-ok",
        )
        assert result.data.summary == "Supplier port delay detected"
        assert result.data.severity == "high"
        assert result.input_tokens == 42
        assert result.output_tokens == 18

        emb = OpenAICompatibleEmbeddingProvider(
            ProviderConfig(base_url=base_url, model="mock-embed-v1", provider_name="mockoon")
        )
        vecs = await emb.embed(texts=["supplier"], correlation_id="cid-mockoon-emb")
        assert vecs == [[0.1, 0.2, 0.3, 0.4]]

        async with httpx.AsyncClient(
            headers={"X-Mock-Scenario": "malformed"}, timeout=5.0
        ) as bad_client:
            bad_llm = OpenAICompatibleLLMProvider(
                ProviderConfig(base_url=base_url, model="mock-model-v1", max_retries=0),
                client=bad_client,
            )
            with pytest.raises(ExternalProviderError):
                await bad_llm.complete_structured(
                    system_prompt="sys",
                    user_prompt="usr",
                    response_model=MockEventAnalysis,
                    correlation_id="cid-mockoon-malformed",
                )

        async with httpx.AsyncClient(
            headers={"X-Mock-Scenario": "error-503"}, timeout=5.0
        ) as err_client:
            err_llm = OpenAICompatibleLLMProvider(
                ProviderConfig(base_url=base_url, model="mock-model-v1", max_retries=1),
                client=err_client,
            )
            with pytest.raises(ExternalProviderError):
                await err_llm.complete_structured(
                    system_prompt="sys",
                    user_prompt="usr",
                    response_model=MockEventAnalysis,
                    correlation_id="cid-mockoon-503",
                )
    finally:
        proc.terminate()
        proc.wait(timeout=5)


@pytest.mark.integration
def test_alembic_upgrade_downgrade_roundtrip_on_postgres() -> None:
    db_url = os.getenv("TEST_POSTGRES_URL")
    if not db_url:
        pytest.skip("TEST_POSTGRES_URL not set")

    env = {**os.environ, "DATABASE_URL": db_url}
    alembic_ini = str(REPO_ROOT / "packages" / "database" / "alembic.ini")
    for args in (
        ["upgrade", "head"],
        ["downgrade", "base"],
        ["upgrade", "head"],
    ):
        subprocess.run(
            ["alembic", "-c", alembic_ini, *args],
            env=env,
            cwd=str(REPO_ROOT),
            check=True,
        )
