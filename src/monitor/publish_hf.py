"""Publish the self-contained static dashboard to the configured HF Space."""

import logging
import os

from huggingface_hub import HfApi

from monitor.sources import ROOT


def publish():
    token = os.getenv("HF_TOKEN")
    if not token:
        logging.info("HF_TOKEN is not configured. Skipping secondary static-site publication.")
        return
    repo_id = os.getenv("HF_SPACE_ID", "drimranbhatti/ai-market-cap-monitor")
    api = HfApi(token=token)
    identity = api.whoami()
    logging.info("Authenticated to Hugging Face as %s", identity.get("name", "unknown"))
    try:
        api.repo_info(repo_id=repo_id, repo_type="space")
    except Exception as exc:
        from huggingface_hub.errors import RepositoryNotFoundError

        if not isinstance(exc, RepositoryNotFoundError):
            raise
        api.create_repo(repo_id=repo_id, repo_type="space", space_sdk="static", exist_ok=True)
    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=ROOT / "site",
        commit_message="Publish weekly AI market-cap research",
    )
    logging.info("Published static dashboard to Hugging Face Space %s", repo_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    publish()
