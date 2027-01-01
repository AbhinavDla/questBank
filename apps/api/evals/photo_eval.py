"""Costs real money, about a cent per case. From apps/api:

uv run python -m evals.photo_eval claude-sonnet-5-6
"""

import sys
import tomllib
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from questbank.ai import AiCallRow, Claude, get_client
from questbank.identity.service import utc_now
from questbank.settings import get_settings
from questbank.verification.domain import Status
from questbank.verification.evals import Case, score
from questbank.verification.photo import (
    Challenge,
    ClaudePhotoJudge,
    PhotoVerifier,
    clean_photo,
)

HERE = Path(__file__).parent


def main(model: str) -> None:
    calls: list[AiCallRow] = []
    claude = Claude(get_client(), model, save=calls.append)
    verifier = PhotoVerifier(ClaudePhotoJudge(claude))
    cases = []
    for case in tomllib.loads((HERE / "cases.toml").read_text())["case"]:
        reference, photo = (
            clean_photo((HERE / "photos" / case[name]).read_bytes())
            for name in ("reference", "photo")
        )
        challenge = Challenge(
            user_id=uuid4(),
            occurrence_id=uuid4(),
            expires_at=utc_now() + timedelta(minutes=2),
            code=case["code"],
            instruction=case["instruction"],
        )
        result = verifier.verify(reference, photo, challenge)
        accepted = result.status is Status.ACCEPTED
        cases.append(Case(case["name"], case["should_accept"], accepted))
        print(f"{case['name']:<36} {result.status:<10} {'; '.join(result.reasons)}")

    report = score(cases)
    dollars = sum(call.cost_millionths for call in calls) / 1_000_000
    print(f"\nprecision {report.precision:.2f}  recall {report.recall:.2f}")
    print(f"cost ${dollars:.2f}")
    print("cheats accepted:", report.cheats_accepted or "none")
    print("honest refused: ", report.honest_rejected or "none")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else get_settings().photo_model)
